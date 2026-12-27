# Third-party speech assets

The source package includes no model weights. The installer downloads and validates the files named in [models.sha256](../server/models.sha256). Internet access is needed once for the libraries and models. The prototype runs its own speech inference after installation.

| Component | Source | Use |
|---|---|---|
| Whisper small, multilingual | [Systran conversion](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) of [Whisper](https://github.com/openai/whisper) | Speech recognition |
| Piper | [Piper voices](https://huggingface.co/rhasspy/piper-voices/tree/main) and [Piper engine](https://github.com/OHF-Voice/piper1-gpl) | Local speech synthesis |
| English Lessac | [Model card](en_US-lessac-medium.card) | English replies and synthetic English tests |
| Hindi Priyamvada | [Model card](hi_IN-priyamvada-medium.card) | Hindi and Hinglish replies |
| Hindi Rohan | [Model card](hi_IN-rohan-medium.card) | Synthetic test audio only |

Review the separate model, software and dataset terms before distribution or commercial use. Priyamvada credits PravalX and the AI4Bharat IndicNLP corpus under CC BY-NC-SA 4.0. The Lessac and Rohan model cards link to the applicable dataset terms. The included voice fixtures contain only scripted administrative questions and requests for referral created for this evaluation.
