// Single-request, CPU-only recognizer. Compile with the pinned whisper.cpp
// source to size its state *after* loading weights and *before* allocating
// the KV cache. The public audio_ctx option alone allocates 30 s every time.
#include "whisper.cpp"
#include <iostream>

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    std::vector<float> pcm(400001);
    std::cin.read(reinterpret_cast<char *>(pcm.data()), pcm.size() * sizeof(float));
    const int n = std::cin.gcount() / sizeof(float);
    if (n < 4800 || n > 400000) return 2;

    auto cp = whisper_context_default_params();
    cp.use_gpu = false;
    cp.flash_attn = n > 160000;
    auto *ctx = whisper_init_from_file_with_params_no_state(argv[1], cp);
    if (!ctx) return 3;
    // One encoder step per 20 ms, plus three seconds of right padding.
    auto &capacity = ctx->model.hparams.n_audio_ctx;
    capacity = std::min(capacity, (n+319)/320 + 150);
    ctx->state = whisper_init_state(ctx);
    if (!ctx->state) return 4;

    constexpr int threads = 1;
    if (whisper_pcm_to_mel(ctx,pcm.data(),n,threads)) return 5;
    std::string lang = argv[2];
    if (lang == "auto") {
        std::vector<float> scores(whisper_lang_max_id()+1);
        if (whisper_lang_auto_detect(ctx,0,threads,scores.data()) < 0) return 6;
        // Hindi and Hindi with English code switching both use the Hindi
        // decoder. Limit detection to the two supported acoustic languages.
        lang = scores[whisper_lang_id("en")] > scores[whisper_lang_id("hi")] ? "en" : "hi";
    } else if (whisper_encode(ctx,0,threads)) return 7;

    auto p = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    p.n_threads = threads;
    // With short Hindi utterances the decoder sometimes starts a second
    // copy of the question. Prefer an end token over looping. Never force a
    // word, numeric value or consent decision into the transcript.
    if (lang == "hi") {
        p.logits_filter_callback = [](whisper_context *c, whisper_state *,
            const whisper_token_data *tok, int count, float *logits, void *) {
            if (count < 3) return;
            logits[whisper_token_eot(c)] += 2.5f;
            for (int i = 0; i + 4 < count; ++i) {
                if (tok[count-3].id == tok[i].id &&
                    tok[count-2].id == tok[i+1].id &&
                    tok[count-1].id == tok[i+2].id) {
                    logits[tok[i+3].id] -= 4.0f;
                }
            }
        };
    }
    p.print_progress = p.print_realtime = p.print_timestamps = false;
    p.no_context = p.no_timestamps = p.single_segment = true;
    p.temperature = p.temperature_inc = 0;
    p.greedy.best_of = 1;
    p.max_tokens = std::min(190, 24 + n/1450);
    p.language = lang.c_str();
    p.initial_prompt = lang == "hi" ? argv[4] : argv[3];
    // The build patch skips only the first encoder pass for this call.
    // Both branches above already calculated this request's encoding.
    if (whisper_full(ctx,p,nullptr,0)) return 8;
    if (whisper_full_n_segments(ctx) != 1) return 9;
    int count=0;
    double score=0;
    for(int j=0;j<whisper_full_n_tokens(ctx,0);++j) {
        if(whisper_full_get_token_id(ctx,0,j) >= whisper_token_eot(ctx)) continue;
        score+=std::log(std::max(1e-8f,whisper_full_get_token_p(ctx,0,j)));
        ++count;
    }
    if(!count || count>=p.max_tokens) return 9;
    std::cout << lang << " " << score/count << " "
              << whisper_full_get_segment_no_speech_prob(ctx,0) << "\n"
              << whisper_full_get_segment_text(ctx,0) << "\n";
    whisper_free(ctx);
}
