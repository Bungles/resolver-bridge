# resolver-bridge

A [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic) extension that gives the [Resolver](https://github.com/Bungles) Android app what Forge's own API doesn't have. It replaces forge-neo-progress-bridge.

- **Live progress:** ADetailer detection counts and tiled-upscaler progress, at the same address as before.
- **Model management:** downloads from Civitai and Hugging Face with progress, pause and resume. Moves, renames and deletes LoRAs, checkpoints, ADetailer models, embeddings, VAEs, text encoders, ControlNet models and upscalers, with their info and previews. Forge's model lists refresh after each change.
- **Forge itself:** restarts Forge, and installs and updates Forge Neo, the extensions Resolver uses and this bridge, from their GitHub releases.

## Install

Remove `forge-neo-progress-bridge` from `extensions` if you have it, then:

```
cd <your Forge Neo install>/extensions
git clone https://github.com/Bungles/resolver-bridge
```

Restart Forge Neo. Installed with git, Resolver can keep the bridge up to date for you.

## Requirements

- [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic) (the `neo` branch of sd-webui-forge-classic)
- Git on the PC, for installs and updates
- [ADetailer-Neo](https://github.com/Haoming02/ADetailer-Neo), only for ADetailer progress

## Safety

- It only touches Forge's model folders.
- It only downloads from Civitai and Hugging Face.
- It only installs or updates Forge Neo, ADetailer-Neo, sd-forge-couple, Tag Autocomplete Neo and itself, from their own repos.
- Deleted models go to the Recycle Bin.
- If Forge runs with `--api-auth`, the bridge uses the same login.
- Installing and updating can be turned off in Forge's Settings > Resolver Bridge. They're off on a public link (`--share` or `--ngrok`) unless you turn them on there.
