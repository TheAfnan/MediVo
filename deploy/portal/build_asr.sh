#!/bin/sh
# Run inside the checksum-verified whisper.cpp v1.8.2 source tree.
set -eu
src="$1"
build="$2"
out="$3"
# Reuse the encoding produced during language detection. The private CLI
# handles exactly one segment, with seek=0, and never shares state.
match='if (!whisper_encode_internal(\*ctx, \*state, seek, params.n_threads,'
test "$(grep -Fc 'if (!whisper_encode_internal(*ctx, *state, seek, params.n_threads,' src/whisper.cpp)" = 1
sed "s/$match/if ((n_samples > 0 || seek != 0) \&\& !whisper_encode_internal(*ctx, *state, seek, params.n_threads,/" src/whisper.cpp > "$build/whisper.cpp"
c++ -O2 -std=c++17 -DNDEBUG -DGGML_USE_CPU -DWHISPER_VERSION='"1.8.2"' \
    -I"$build" -Isrc -Iinclude -Iggml/include "$src" -o "$out" \
    -L"$build/ggml/src" -lggml -lggml-cpu -lggml-base -lm -ldl -pthread
