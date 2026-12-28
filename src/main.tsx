import { HelperPage } from "./Follow";
import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { createRoot } from "react-dom/client";
import { CallLocked } from "./TimeCheck";
import { WifiOff } from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/source-serif-4";
import "@fontsource-variable/noto-sans-devanagari";
import "./styles.css";
import { portalStorage } from "./preview";
import { Login, TestInbox } from "./Login";
import { Staff } from "./Staff";
import { Dashboard } from "./Dashboard";
import {
  api,
  Busy,
  clearDemoTab,
  Locale,
  notifyTabs,
  previewDemo,
  startDemoTab,
  useLocale,
  type Account,
} from "./shared";

// Only a direct local rehearsal link loads the simulator and its styles.
const RehearsalPhone =
  import.meta.env.MODE !== "portal" &&
  ["/phone", "/line"].includes(location.pathname)
    ? lazy(() =>
        import("./PhoneSimulator").then((m) => ({ default: m.PhoneSimulator })),
      )
    : null;
const staff = window.location.pathname === "/staff";
const inbox = window.location.pathname === "/inbox";
async function endSessions() {
  await Promise.all([api("logout", {}), api("inbox/lock", {})]);
  clearDemoTab();
  portalStorage.removeItem("mv-signout");
  notifyTabs("lock");
  notifyTabs("logout");
}
function App() {
  const { t, lang } = useLocale();
  const [account, setAccount] = useState<Account | null>(null);
  const [returning, setReturning] = useState(false);
  const [recovered, setRecovered] = useState(false);
  const [online, setOnline] = useState(navigator.onLine);
  const [expired, setExpired] = useState(false);
  const [stage, setStage] = useState<
    "login" | "paused" | "offline" | "loading" | "account" | "inbox"
  >("loading");
  const operation = useRef(0);
  const meeraPreview = useRef(false);
  const locking = useRef<Promise<void> | null>(null);
  const lock = useCallback(async () => {
    if (locking.current) return locking.current;
    locking.current = api("voice/disconnect", {})
      .then(() => {
        clearDemoTab();
        portalStorage.setItem("mv-call", "locked");
        notifyTabs("lock");
      })
      .finally(() => {
        locking.current = null;
      });
    return locking.current;
  }, []);
  const pause = useCallback(() => {
    if (inbox || staff) return;
    operation.current++;
    setAccount(null);
    setRecovered(false);
    setReturning(true);
    setStage("paused");
    portalStorage.setItem("mv-call", "pause");
    if (navigator.onLine) void lock().catch(() => {});
  }, [lock]);
  const offline = useCallback(() => {
    setOnline(navigator.onLine);
    if (!inbox && !staff && portalStorage.getItem("mv-call")) {
      pause();
      return;
    }
    operation.current++;
    setAccount(null);
    setStage("offline");
  }, [pause]);
  const load = useCallback(
    async (reason: "open" | "meera" | "login" | "sync" = "open") => {
      const n = ++operation.current;
      if (!navigator.onLine) {
        offline();
        return;
      }
      if (staff || inbox) {
        setStage("inbox");
        return;
      }
      setStage("loading");
      let automatic = false;
      try {
        let fresh = reason === "login";
        const interrupted = portalStorage.getItem("mv-call");
        if (interrupted && !fresh) {
          if (interrupted !== "locked") await lock();
          if (n !== operation.current) return;
        }
        if (portalStorage.getItem("mv-signout")) await endSessions();
        // Auto-entry is for opening the preview, never a sign-out, another
        // tab's updates, or a manual login for a different patient.
        if (reason === "open" || reason === "meera") {
          const demo = await previewDemo();
          if (n !== operation.current) return;
          const requested =
            reason === "meera" || location.pathname === "/meera"
              ? "meera"
              : new URLSearchParams(window.location.search).get("demo");
          const explicit =
            !interrupted && (requested === "meera" || requested === "arjun");
          if (explicit && location.search)
            window.history.replaceState(null, "", location.pathname);
          automatic = !!demo.autoMeera && requested !== "arjun";
          // Preserve the current patient across phone views. On disconnect,
          // let the visitor choose the profile that owns the interrupted task.
          if (
            demo.publicDemo &&
            reason === "open" &&
            !explicit &&
            (demo.signedIn || interrupted)
          ) {
            automatic = false;
          }
          if (automatic || (demo.direct && explicit)) {
            try {
              await api("demo/start", {
                patient: requested === "arjun" ? "MV-2086" : "MV-1042",
              });
              fresh = true;
            } catch (e) {
              const error = (e as Error).message;
              if (automatic && error === "signed_in") {
                // Keep another patient's session intact in their own tab.
                await startDemoTab();
                fresh = true;
              } else if (
                automatic ||
                !["expired", "signed_in", "unavailable", "slow"].includes(error)
              )
                throw e;
            }
          }
        }
        if (n !== operation.current) return;
        if (interrupted && !fresh) {
          setAccount(null);
          setReturning(true);
          setStage("login");
          return;
        }
        const readAccount = async () => {
          const recoveredCall =
            interrupted && fresh
              ? await api<unknown>("voice/recover", {})
              : null;
          return { recoveredCall, next: await api<Account>("me") };
        };
        const { recoveredCall, next } = await readAccount().catch(
          async (error: Error) => {
            if (
              !automatic ||
              error.message !== "signed_out" ||
              n !== operation.current
            )
              throw error;
            // The preview may discard Set-Cookie even after a successful sign-in.
            await startDemoTab();
            return readAccount();
          },
        );
        if (operation.current !== n) return;
        meeraPreview.current =
          next.patient.code === "MV-1042" &&
          (automatic || (reason === "sync" && meeraPreview.current));
        if (fresh) portalStorage.removeItem("mv-call");
        setRecovered(!!recoveredCall);
        setReturning(false);
        setAccount(next);
        setExpired(false);
        setStage("account");
        if (reason === "meera") notifyTabs("login");
      } catch (e) {
        if (operation.current !== n) return;
        if (!automatic && (e as Error).message === "signed_out") {
          setAccount(null);
          setStage("login");
        } else offline();
      }
    },
    [offline, lock],
  );
  const expire = useCallback(() => {
    operation.current++;
    setAccount(null);
    if (portalStorage.getItem("mv-call") === "active") {
      pause();
      return;
    }
    if (meeraPreview.current) {
      clearDemoTab();
      void load();
      return;
    }
    setExpired(true);
    setStage("login");
  }, [pause, load]);
  const logout = async () => {
    operation.current++;
    setAccount(null);
    setStage("loading");
    portalStorage.removeItem("mv-call");
    setRecovered(false);
    setReturning(false);
    portalStorage.setItem("mv-signout", "pending");
    try {
      await endSessions();
      setExpired(false);
      setStage("login");
    } catch {
      offline();
    }
  };
  useEffect(() => {
    load();
    const sync = (e: StorageEvent) => {
      if (staff || inbox) return;
      if (e.key === "mv-call" && e.newValue === "pause") {
        operation.current++;
        setAccount(null);
        setRecovered(false);
        setReturning(true);
        setStage("paused");
      }
      if (e.key === "mv-sync" && !e.newValue?.startsWith("lock")) {
        if (
          e.newValue?.startsWith("visits") &&
          portalStorage.getItem("mv-call")
        )
          return;
        if (e.newValue?.startsWith("login") && portalStorage.getItem("mv-call"))
          return;
        void load("sync");
      }
    };
    const restore = (e: PageTransitionEvent) => {
      if (e.persisted) load();
    };
    const backOnline = () => {
      setOnline(true);
      if (!staff && !inbox && portalStorage.getItem("mv-call") === "pause")
        void lock().catch(() => {});
    };
    window.addEventListener("online", backOnline);
    window.addEventListener("storage", sync);
    window.addEventListener("pageshow", restore);
    window.addEventListener("offline", offline);
    return () => {
      window.removeEventListener("online", backOnline);
      window.removeEventListener("storage", sync);
      window.removeEventListener("pageshow", restore);
      window.removeEventListener("offline", offline);
    };
  }, [load, offline]);
  useEffect(() => {
    if (!account) return;
    const delay = Math.max(0, Date.parse(account.expires) - Date.now());
    const timeout = setTimeout(expire, delay);
    const focus = () => {
      if (Date.parse(account.expires) <= Date.now()) expire();
    };
    window.addEventListener("focus", focus);
    return () => {
      clearTimeout(timeout);
      window.removeEventListener("focus", focus);
    };
  }, [account, expire]);
  useEffect(() => {
    document.documentElement.lang = lang + "-IN";
    document.title =
      "Medivo · " +
      (staff
        ? t("Staff review", "स्टाफ़ समीक्षा")
        : inbox
          ? t("Test inbox", "टेस्ट इनबॉक्स")
          : RehearsalPhone
            ? t("Keypad simulator", "कीपैड सिम्युलेटर")
            : t("Patient portal", "मरीज़ पोर्टल"));
  }, [lang]);
  if (stage === "loading")
    return (
      <main className="center">
        <Busy />
      </main>
    );
  if (stage === "paused")
    return <CallLocked online={online} retry={() => void load()} />;
  if (stage === "offline")
    return (
      <main className="center">
        <WifiOff size={38} />
        <h2>{t("Connection unavailable", "कनेक्शन उपलब्ध नहीं है")}</h2>
        <p>
          {t(
            "Check your connection and try again.",
            "कनेक्शन जाँचें और फिर कोशिश करें।",
          )}
        </p>
        <button className="primary" onClick={() => void load()}>
          {t("Try again", "फिर कोशिश करें")}
        </button>
      </main>
    );
  if (stage === "inbox") return staff ? <Staff /> : <TestInbox />;
  if (stage === "account" && account && RehearsalPhone)
    return (
      <Suspense fallback={<Busy />}>
        <RehearsalPhone patient={account.patient} expire={expire} />
      </Suspense>
    );
  if (stage === "account" && account)
    return (
      <Dashboard
        key={account.patient.code}
        pause={pause}
        recovered={recovered}
        account={account}
        logout={logout}
        expire={expire}
        refresh={async () => {
          const token = operation.current;
          try {
            const next = await api<Account>("me");
            if (token === operation.current) setAccount(next);
          } catch (e) {
            if (token === operation.current) {
              if ((e as Error).message === "signed_out") expire();
              else offline();
            }
          }
        }}
      />
    );
  return (
    <Login
      returning={returning}
      onLogin={(meera) => load(meera ? "meera" : "login")}
      expired={expired}
    />
  );
}

function Root() {
  const [lang, set] = useState<"hi" | "en">(
    portalStorage.getItem("mv-language") === "hi" ? "hi" : "en",
  );
  return (
    <Locale.Provider
      value={{
        lang,
        setLang: (l) => {
          set(l);
          portalStorage.setItem("mv-language", l);
        },
      }}
    >
      {location.pathname === "/pickup" ? <HelperPage /> : <App />}
    </Locale.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<Root />);
