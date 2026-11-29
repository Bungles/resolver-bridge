# Resolver Bridge

A Forge Neo extension for the Resolver Android app. It lets Resolver:

- **Show real progress**: ADetailer detection counts and tiled-upscaler progress (replaces `forge-neo-progress-bridge`).
- **Manage models**: browse, download, move, rename and delete LoRAs, checkpoints, ADetailer models, embeddings, VAEs,
  text encoders, ControlNet models and upscalers from Civitai and Hugging Face.
- **Show images before ADetailer**: the last 24, kept in memory only.
- **Look after Forge**: restart it, update Forge Neo, and install, update, turn on/off or uninstall the extensions
  Resolver uses.

## Install

1. If you have the old `forge-neo-progress-bridge`, remove it from `extensions` (or remove it later from Resolver).
2. In Forge's `extensions` folder:
   ```
   git clone https://github.com/Bungles/resolver-bridge
   ```
3. Restart Forge Neo.

Installed with git, Resolver keeps it up to date (Config > System Settings > FORGE & EXTENSIONS). Git must be on the PC.

## Safety

- **Model files only**: it only touches Forge's own model folders (and folders inside them), and only model files with
  their info and preview files. Paths that lead anywhere else are refused.
- **Recycle Bin**: deleted models and uninstalled extensions go to the Recycle Bin, unless you turn on *Delete
  permanently* in Resolver.
- **Downloads**: only from Civitai and Hugging Face. Your Civitai key and Hugging Face token are used for the one
  download and never stored.
- **Login**: with Forge's `--api-auth`, every route needs the same login. Use it if Forge can be reached from outside
  your home network.
- **Updates**: installing and updating can be switched off in Forge's Settings > Resolver Bridge. On a public link
  (`--share` / `--ngrok`) they're off unless you also turn on *Also on a public link*.
- **Restarting**: only works when Forge was started from `webui.bat` (or `webui-user.bat`).
- **What it updates**: Forge Neo's full releases, ADetailer-Neo, sd-forge-couple, Tag Autocomplete Neo and itself.
  Nothing else.

## Files it keeps

In its own folder (not in the repo, so updates keep them):

- `hashes.json`: checksums, so they aren't worked out twice.
- `downloads.json`: unfinished downloads, so they carry on after a restart.
- `state.json`: the Forge release to go back to.

Beside each downloaded model, the same files Civitai Browser Neo writes: `name.json`, `name.api_info.json` and
`name.preview.<ext>`.
