# resolver-bridge

A Forge Neo extension for the Resolver app. It replaces forge-neo-progress-bridge and does two jobs:

- **Progress** (`scripts/bridge.py`, unchanged): ADetailer detection counts and tiled-upscaler progress at
  `GET /forge-neo-progress-bridge/status`, the same address as before.
- **Model management** (`scripts/rb_models.py`): lists, downloads, moves, renames and deletes LoRAs, checkpoints,
  ADetailer models, embeddings, VAEs, text encoders, ControlNet models and upscalers for Resolver's Civitai tab, LoRA
  Manager and Checkpoint window, under `/resolver-bridge/`. It also writes Civitai's info beside a model added by hand
  (once Resolver has found it on Civitai by its checksum). After each download it refreshes Forge's list for that
  kind itself (as Forge's own refresh buttons do), so new models show in Forge whether or not Resolver is open.
  Since 1.5.1 it can also take such a link off again (`POST /resolver-bridge/unlink`), for a file linked to the wrong
  page: the keys it wrote in `name.json` go (Forge's own stay), with `name.api_info.json` and the preview. The model
  file isn't touched.
  Since 1.5.2 a download that failed can be tried again (Resolver's RETRY): it carries on from what it had downloaded.
- **Before ADetailer** (`scripts/rb_models.py`, 1.5.0): keeps the last 24 images as they were before ADetailer changed
  them, by seed, in memory only (gone when Forge restarts), for Resolver's viewer (hold a result: BEFORE ADETAILER).
  `GET /resolver-bridge/ad-before?seed=N` gives the PNG. ADetailer's own "Save images before ADetailer" option is
  not needed and not changed.
  Since 1.5.3 it finds ADetailer through Forge's own list of loaded scripts (Forge Neo doesn't list them as Python
  modules, so 1.5.0-1.5.2 never found it).
- **Forge itself** (`scripts/rb_system.py`): restarts Forge, and shows and installs updates to Forge Neo and the
  extensions Resolver uses, for Resolver's Config > System Settings (RESTART FORGE, FORGE & EXTENSIONS).

## Install

Move `forge-neo-progress-bridge` out of `extensions` (this replaces it; with both, the progress patches would load
twice). Then, in the `extensions` folder:

```
git clone https://github.com/Bungles/resolver-bridge
```

(or Forge's Extensions tab > Install from URL, when Forge isn't started with `--listen`), and restart Forge Neo. The
first start installs Send2Trash (deleted models go to the Recycle Bin) and pyzipper (password-locked zips). Installed
with git, Resolver can update it (Config > System Settings > FORGE & EXTENSIONS); copied in from a zip, it's updated by
hand.

## What it can reach

Only the model folders Forge itself uses, and the folders inside them: the LoRA folder (`--lora-dir`, normally
`models/Lora`), `models/Stable-diffusion`, `models/adetailer`, the embeddings folder (`--embeddings-dir`, normally
`models/embeddings`), `models/VAE`, `models/text_encoder`, the ControlNet folder (`--controlnet-dir`, normally
`models/ControlNet`) and the upscaler folder (`--esrgan-models-path`, normally `models/ESRGAN`).

- Every path is relative to one of those and is checked after resolving links, so `..`, absolute paths, drive letters
  and links pointing elsewhere are refused.
- Only model files of that folder's kind (`.safetensors`, `.ckpt`, `.pt`, `.gguf`...; for ADetailer what ADetailer
  itself loads: `.pt`, `.tflite`, `.task`) are listed, moved, renamed or deleted, each with the
  info and preview files beside it.
- Deleting sends files to the Recycle Bin (without Send2Trash nothing is deleted), unless Resolver's Delete permanently is on.
- Downloads come only from Civitai over https. The Civitai API key arrives with each download and is used for that
  download only, never stored or written to the console.
- With Forge's `--api-auth`, every route asks for the same username and password as Forge's API. Without it, anyone who
  can reach Forge's port can use these routes, as they can Forge's own API: keep `--api-auth` on if Forge is reachable
  from outside your home network.

The only files it writes outside the model folders are in its own folder: `hashes.json` (checksums of models that have
no info file, so they aren't worked out twice), `downloads.json` (downloads, without keys, so a restart
pauses unfinished ones rather than losing them, and finished ones stay listed for a week) and `state.json` (the Forge Neo release before its last update from Resolver).

## Restarting and updating Forge

- **Restart** works when Forge was started from `webui.bat` (or `webui-user.bat`, or a launcher that runs it): Forge
  exits and the batch file starts it again in the same window. Started another way, the bridge says so and does
  nothing.
- **Updates** follow Forge's Settings > Resolver Bridge > *Allow Resolver to install and update* (on unless you turn it
  off). With Forge on a public link (`--share` or `--ngrok`), where anyone who finds the address could reach it, they
  also need *Also on a public link* (off until you turn it on at the PC). Restarts and reading versions work either way.
- **Forge Neo**: only full releases on Forge's own branch, from its own GitHub repo. Forge's own files become the
  release's, as Forge's Extensions tab updates an extension: changes made to them by hand are replaced. Files git
  ignores (`webui-user.bat`, `config.json`, `styles.csv`, models, extensions, outputs, the venv) are never touched.
- **Extensions**: only ADetailer-Neo, sd-forge-couple and Tag Autocomplete Neo, from their GitHub repos; updated as
  Forge's Extensions tab does (fetch, then reset to upstream), installed with `git clone`. Git must be on the PC.
  They can also be turned on and off (Forge's own list of turned-off extensions, as its Extensions tab) and uninstalled
  (the folder to the Recycle Bin, or deleted if Resolver's *Delete permanently* is on). Their settings in Forge's
  `config.json` stay, for a later install.
- **Resolver Bridge** itself: a git copy updates the same way, from this repo. Its own files beside the code
  (`hashes.json`, `downloads.json`, `state.json`) aren't in the repo, so updates keep them. Another copy in
  `extensions` (an old `forge-neo-progress-bridge` folder) is named in Resolver, as both would load, and can be removed
  from there. Resolver never turns off or removes the bridge itself.
- Versions are read from the PC each time, so updates made another way show too. Each takes effect after a restart.

## Hugging Face

Downloads also come from huggingface.co (Resolver's Civitai tab, HUGGING FACE). The file is checked against Hugging
Face's own checksum (its LFS SHA256), and the info file beside it records the repo and file (hfRepo, hfFile) so Resolver
can tell when the file has changed there. A gated model needs Resolver's Hugging Face token: it is sent to huggingface.co
only, for that download, and never kept on the PC.

## Zipped models

Some models (often ADetailer ones) come zipped on Civitai. The zip is checked against Civitai's checksum, then only the
model files inside are unzipped into the download's folder (folders inside the zip are ignored, so nothing lands
anywhere else; nothing already there is overwritten; at most 16 GB in all), each gets its own info files, and the zip
is deleted. A locked zip is tried with the passwords Resolver found on the model page; if none opens it, the download
waits as "locked" until Resolver sends the password (never kept) or it's cancelled (the zip is then deleted).

## A name that's taken

Some makers give every version the same file name. When an update would land on a file that's already there, Resolver
sends a second name (`name (v3).safetensors`) and the bridge uses that, then `name (v3) (2)` and so on. Nothing is
overwritten. Without a second name, a taken name is refused as before.

## Deleting

DELETE puts the model and the files beside it in the Recycle Bin, never deletes them outright. The model goes first; if it
can't, nothing does. On Windows, if Send2Trash is refused, PowerShell's own Recycle Bin call is tried; if that's refused
too (often because Forge still has the file open after using it), Resolver says so and nothing is deleted.
Resolver then clears VRAM (Forge's own unload-checkpoint) and tries once more.

With Delete permanently on (Resolver's Config > Interface, under Show browser; off unless turned on) the model and the
files beside it are deleted for good instead, never in the Recycle Bin. Bridges before 1.3.3 ignore it and use the bin.

## Files beside a downloaded model

As Civitai Browser Neo writes them, so Forge, Neo and Resolver all read them: `name.json` (trigger words, base model,
Civitai's ids, checksum), `name.api_info.json` (Civitai's version details) and `name.preview.<ext>`.
