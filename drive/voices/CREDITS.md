# Voices

The clips in this folder are synthetic speech, made for the game with [Piper](https://github.com/OHF-Voice/piper1-gpl). No actor was recorded, and no character is modelled on a real person.

| Packs | Voice model | Trained on | Licence |
|---|---|---|---|
| v01sv-v05sv | sv_SE-alma-medium (yeagersthlm) | NST Swedish TTS dataset, Språkbanken, National Library of Norway | CC BY 4.0 |
| v06sv-v10sv | sv_SE-nst-medium (KBLab, National Library of Sweden) | NST Swedish TTS dataset | CC0 |
| v01en-v10en | en_GB-vctk-medium | VCTK Corpus 0.92, University of Edinburgh | CC BY 4.0 |

Changes: the Swedish voices were given other pitches and timbres to make five people of each, and all clips were trimmed and levelled.

Format of a `.bin`: 4 bytes length (little endian), a JSON table `{sentence: [start, size]}`, then the clips as mp3.
