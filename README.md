# Resolver Bridge

A Forge Neo extension for the Resolver Android app. Version 1.7.

## What it does

- **Real progress**: ADetailer detection counts (how many faces or hands, which pass, which image in the batch) and
  tiled-upscaler progress, so Resolver can show what Forge is actually doing. Replaces `forge-neo-progress-bridge`.
  Works with ADetailer-Neo and ADetailer Ultimate. With ADetailer Ultimate it also says what each box is (its class),
  the areas a pass will redraw in order, and which one it's redrawing now.
- **ADetailer Ultimate extras**: *Group by class* redraws a pass's boxes class by class (the same boxes, in a different
  order); each detection model's class names, so Resolver can hide class options a model doesn't use and suggest the
  names it knows; and the inpainting size setting the two ADetailers name differently is kept valid for the one Forge
  loaded.
- **Redraw size kept within the picture**: with *Inpaint only masked*, an area as wide or tall as the picture made Forge
  stretch the picture's edge to fill ADetailer's redraw size. The redraw size is reshaped to fit instead (same area;
  a width and height set by hand are left alone).
- **Models**: browse, download, move, rename and delete LoRAs, checkpoints, ADetailer models, embeddings, VAEs, text
  encoders, ControlNet models and upscalers, with downloads from Civitai and Hugging Face. Downloads queue one at a
  time, resume after a restart, are checked against Civitai's checksum, and unzip models that come zipped (also
  password-locked ones). Forge's own model lists are refreshed after each download.
- **Images before ADetailer**: each image as it was before ADetailer changed it, so Resolver can compare. Resolver
  fetches it as the image arrives and keeps its own copy; the bridge holds only the last 24 (up to 160 MB), in memory.
- **Styles upload**: replace Forge's `styles.csv` with Resolver's styles. The old file goes to the Recycle Bin.
- **Delete originals**: with Resolver's *Delete originals on the PC* on, deleting an image from Resolver's History also
  deletes the copy Forge saved in its txt2img or img2img output folder.
- **Error 500 guard**: an unloaded model left in Forge's loaded-model list made images fail with error 500
  ("'NoneType' object is not callable"), mostly in batches that switch checkpoints. It's taken out first.
- **Looks after Forge**: restart Forge, update Forge Neo to a newer release (or back to the one before), and install,
  update, turn on or off, or uninstall the extensions Resolver uses (ADetailer-Neo or ADetailer Ultimate,
  sd-forge-couple, Tag Autocomplete Neo). Only one ADetailer can be on: turning one on turns the other off. Resolver
  also hides the options of an extension that's turned off.
- **Forge settings that need a restart**: Resolver can change Forge's Resolution Step and ADetailer's Max Tabs. The
  bridge says which values Forge is running with, and reloads Forge's UI for Max Tabs (Resolution Step needs a restart).

## Install

1. If you have the old `forge-neo-progress-bridge`, remove it from `extensions` (or remove it later from Resolver).
2. In Forge's `extensions` folder:
   ```
   git clone https://github.com/Bungles/resolver-bridge
   ```
3. Restart Forge Neo.

Installed with git, Resolver keeps it up to date (Config > System Settings > FORGE & EXTENSIONS). Git must be on the PC.
On first start it installs Send2Trash (Recycle Bin) and pyzipper (password-locked zips).

## Safety

- **Model files only**: it only touches Forge's model folders (and folders inside them), and only model files with
  their info and preview files. Paths that lead anywhere else are refused.
- **Outside the model folders**: only Forge's styles file, and images in Forge's txt2img and img2img output folders.
  An image is deleted only when its generation info is the same as the one deleted in Resolver (never a copy made in
  Forge's Extras tab).
- **Recycle Bin**: deleted models, uninstalled extensions and replaced styles files go to the Recycle Bin, unless you
  turn on *Delete permanently* in Resolver. Deleted originals are deleted for good.
- **Downloads**: only from Civitai and Hugging Face, over https. Your Civitai key and Hugging Face token are used for
  that one download and never stored or logged.
- **Login**: with Forge's `--api-auth`, every route needs the same login, except the progress route (it only holds
  counts). Use `--api-auth` if Forge can be reached from outside your home network.
- **Updates**: installing and updating can be switched off in Forge's Settings > Resolver Bridge. On a public link
  (`--share` / `--ngrok`) they're off unless you also turn on *Also on a public link*.
- **Restarting**: only works when Forge was started from `webui.bat` (or `webui-user.bat`). Reloading Forge's UI works
  however it was started, but not with `--nowebui`.
- **What it updates**: Forge Neo's full releases, ADetailer-Neo, ADetailer Ultimate, sd-forge-couple, Tag Autocomplete
  Neo and itself. Nothing else.

## Files it keeps

In its own folder (not in the repo, so updates keep them):

- `hashes.json`: model checksums, so they aren't worked out twice.
- `downloads.json`: unfinished downloads, so they carry on after a restart.
- `state.json`: the Forge release to go back to.
- `outputs.jsonl`: where Forge saved each image, so Resolver can delete the original.

Beside each downloaded model, the same files Civitai Browser Neo writes: `name.json`, `name.api_info.json` and
`name.preview.<ext>`.

## Routes

All under `/resolver-bridge/` except the first.

| Route | What it does |
| --- | --- |
| `GET /forge-neo-progress-bridge/status` | ADetailer counts (with ADetailer Ultimate: classes, the areas in order, the one being redrawn) and upscaler progress |
| `GET info` | version, model folders, what works, free space, the Resolution Step and Max Tabs Forge runs with, Max Tabs as saved, which ADetailer is loaded |
| `GET models?kind=` · `GET preview` | the models of a kind, a model's preview |
| `POST download` · `POST download/name` · `GET downloads` · `POST downloads/{id}/resume \| cancel \| password` · `POST downloads/clear` | downloads |
| `POST move` · `rename` · `delete` · `refresh` · `describe` · `unlink` | one model and the files beside it |
| `GET ad-before?seed=` | the image before ADetailer |
| `GET ad-classes` | each ADetailer Ultimate detection model's classes (or that it takes any class) |
| `POST styles` | Forge's styles file replaced |
| `POST outputs/delete` | originals in Forge's output folders deleted |
| `POST reload-ui` | Forge's UI reloaded (running downloads paused first) |
| `POST restart` · `GET system` · `POST system/forge \| extension \| install \| enable \| uninstall` | Forge and its extensions |

## License

MIT. See [LICENSE](LICENSE).
