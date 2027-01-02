# Resolver Bridge

A Forge Neo extension for the Resolver Android app. Version 1.8.

Works with Resolver 3.3 or later. A phone must be paired with the bridge before it can use it (see *Install and
pair*).

## Thanks

Resolver is made by [bojrodev](https://github.com/bojrodev). Thank you for the app this bridge exists for, for taking so
many of my changes into Resolver, and for the phone pairing, the **Resolver Bridge** tab in Forge and the safety layer,
which are your work and are merged into this release so that one bridge serves both apps.

## What it does

- **Real progress**: ADetailer detection counts (how many faces or hands, which pass, which image in the batch) and
  tiled-upscaler progress, so Resolver can show what Forge is actually doing. Replaces `forge-neo-progress-bridge`.
  Works with ADetailer-Neo and ADetailer Ultimate. With ADetailer Ultimate it also says what each box is (its class),
  the areas a pass will redraw in order, and which one it's redrawing now.
- **ADetailer Ultimate extras**: *Group by class* redraws a pass's boxes class by class (the same boxes, in a different
  order); *Exclude* with YOLO-World and YOLOE models, which ADetailer Ultimate only applies to models with fixed
  classes (the model's other saved classes are detected instead; "people" excludes "person"); each detection model's
  class names, so Resolver can hide class options a model doesn't use and suggest the names it knows; and the
  inpainting size setting the two ADetailers name differently is kept valid for the one Forge loaded.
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

## Install and pair

1. Stop Forge. Move older copies of Resolver Bridge and `forge-neo-progress-bridge` out of Forge's `extensions` folder.
2. Install it in one of two ways:
   - **With git** (Resolver keeps it up to date, Config > System Settings > FORGE & EXTENSIONS; Git must be on the PC).
     In Forge's `extensions` folder:
     ```
     git clone https://github.com/Bungles/resolver-bridge
     ```
   - **From the ZIP**: [resolver-bridge.zip](https://github.com/Bungles/resolver-bridge/releases/latest/download/resolver-bridge.zip).
     Extract it into `extensions` and check for `extensions/resolver-bridge/scripts/bridge.py` (if there are two nested
     `resolver-bridge` folders, move the inner one up). From 1.8.1 a ZIP install checks GitHub's releases and can be
     updated from the phone like a git one (it downloads the latest release's ZIP). By hand: finish downloads, stop
     Forge, back up the folder and extract the new ZIP over the same path.
3. Start Forge Neo with `--listen --api`. On first start it installs Send2Trash (Recycle Bin) and pyzipper
   (password-locked zips).
4. On the Forge PC, open Forge (`http://127.0.0.1:7860`, or your port) and its **Resolver Bridge** tab. Pick the address
   your phone can reach and click **Pair a phone**.
5. In Resolver, turn on **Advanced Control** in Config, then **Connection > Scan QR** (or type the eight characters and
   tap **Pair**). With Forge's `--api-auth`, set the Forge login on the phone first.
6. Turn on **Config > Interface > Show browser** for Civitai, Hugging Face, the models on the PC and downloads.

A code lasts five minutes or five wrong guesses; **Cancel code** ends it sooner. Up to five phones (or tablets) can be
paired; pairing one more disconnects the oldest, and pairing the same app again replaces its old pairing (Resolver 3.8
and later send an ID of their own installation; older ones don't, so each pairing of theirs counts as a new phone). **Forget this PC** on the phone, or **Disconnect** beside a phone in the
Forge tab, ends that phone's pairing. If the tab can't be
opened, run **Bridge Settings.py** on the PC (Python with Tk) to make a code without Forge running.

The Resolver Bridge tab only works in a browser on the Forge PC itself, at `http://127.0.0.1:<port>`. If it refuses,
the Forge console says why (a line starting `[resolver-bridge] Resolver Bridge tab refused:`).

The pairing is kept per install folder (under `~/.resolver-bridge` on the PC), so moving the extension may need
pairing again. Backups from Resolver include it, in plain text, only when *Keys and Logins* is ticked.

## Safety

- **Model files only**: it only touches Forge's model folders (and folders inside them), and only model files with
  their info and preview files. Paths that lead anywhere else are refused.
- **Outside the model folders**: only Forge's styles file, and images in Forge's txt2img and img2img output folders.
  An image is deleted only when its generation info is the same as the one deleted in Resolver (never a copy made in
  Forge's Extras tab).
- **Recycle Bin**: deleted models, uninstalled extensions, replaced styles files and deleted originals go to the
  Recycle Bin, unless *Delete permanently* is on in Resolver and allowed on the PC.
- **Downloads**: only from Civitai and Hugging Face, over https. Your Civitai key and Hugging Face token are used for
  that one download and never stored or logged.
- **Login**: with Forge's `--api-auth`, every route needs the same login, except the progress route (it only holds
  counts). Use `--api-auth` if Forge can be reached from outside your home network. Over plain HTTP the login and the
  pairing travel unencrypted, so use a trusted network or HTTPS.
- **Pairing**: without it, only the progress counts are served. A paired phone can read and manage models, previews,
  downloads, styles and originals, reload Forge's UI and read its status.
- **Allowed on the PC only**: restarting Forge, updates and extensions, and deleting for good each need ticking in the
  Resolver Bridge tab in Forge on the PC. Resolver picks a change up the next time it reads Forge (opening FORGE &
  EXTENSIONS, or an action being refused). A public link (`--share` / `--ngrok`) needs a switch of its own. Keep them
  off unless you need them.
- **Preview links**: a picture in an `<img>` can't carry the pairing, so a paired phone asks for a preview key and
  puts it in the picture's link. The key opens model previews only, lasts ten minutes, works only for the phone it was
  made for, and ends when Forge restarts or the phone is disconnected. It also stands in for Forge's `--api-auth` login
  on that one route, and can show in the Forge console's request log.
- **Updates from the phone** run Git (a ZIP install of this bridge downloads its latest release's ZIP from github.com
  instead) and can install code, so check the sources first. A ZIP update keeps the copy it replaces in
  `~/.resolver-bridge/<install>/bridge-backup`.
- **Files changed on the PC**: an update is refused while files of that repository are changed, and the phone lists them.
  **Update anyway** copies them (and a `changes.patch`) to `~/.resolver-bridge/<install>/update-backups/`, then takes
  the new version. Forge Neo's `webui-user.bat` and `webui-user.sh` (its launch settings) never stop an update: they're
  kept as they are, and never copied.
- **Restarting**: only works when Forge was started from `webui.bat` (or `webui-user.bat`). Reloading Forge's UI works
  however it was started, but not with `--nowebui`.
- **What it updates**: Forge Neo's full releases, ADetailer-Neo, ADetailer Ultimate, sd-forge-couple, Tag Autocomplete
  Neo and itself. Nothing else.

## Switching to the stock bridge

An app can switch this folder (`POST system/bridge-source`, with updates allowed in the Resolver Bridge tab) to the
stock Resolver Bridge by bojrodev, from his latest release ZIP. The folder keeps its name and its own files, so the
most recently paired phone stays paired and downloads carry on; this bridge's extras (ADetailer extras, several phones,
preview links) stop. The copy that was there is kept in `~/.resolver-bridge/<install>/bridge-backup` until the next
switch. Restart Forge afterwards.

The stock bridge can't switch back by itself. To return: stop Forge, delete the `resolver-bridge` folder in
`extensions` and install this one again (git clone or the ZIP, as in *Install and pair*), or copy `bridge-backup` back.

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
| `POST pair` · `GET /resolver-bridge/desktop` | pairing a phone; the Forge tab's own page |
| `GET info` | version and pairing; once paired, `build: "bungles"` (how an app can tell this bridge from the stock one, whatever their version numbers), what the PC allows, what works, ControlNet's unit count (running and saved), free space, the Resolution Step and Max Tabs Forge runs with, Max Tabs as saved, which ADetailer is loaded |
| `GET models?kind=` · `GET preview` · `GET preview-key` | the models of a kind, a model's preview, a key for preview links |
| `POST download` · `POST download/name` · `GET downloads` · `POST downloads/{id}/resume \| cancel \| password` · `POST downloads/clear` | downloads |
| `POST move` · `rename` · `delete` · `refresh` · `describe` · `unlink` | one model and the files beside it |
| `GET ad-before?seed=` | the image before ADetailer |
| `GET ad-classes` | each ADetailer Ultimate detection model's classes (or that it takes any class) |
| `POST styles` | Forge's styles file replaced |
| `POST outputs/delete` | originals in Forge's output folders deleted |
| `POST reload-ui` | Forge's UI reloaded (running downloads paused first) |
| `POST restart` · `GET system` · `POST system/forge \| extension \| install \| enable \| uninstall \| bridge-source` | Forge and its extensions (`system` also says what the PC allows); `bridge-source` switches to the original bridge or to this one from git |

## Version numbers

`info` gives two: `version` is this bridge's release (1.8); `apiVersion` (1.8.1) is the feature level Resolver checks,
as the stock bridge reports it. Both are right.

## QR codes

Codes are made on the PC with [Nayuki's QR Code generator](https://www.nayuki.io/page/qr-code-generator-library) 1.8.0
(MIT, its license in `rb_qrcodegen.py`). A code holds a one-time code and, optionally, the PC's private address. Keep it
private.

## Tests

`python -m pytest -q test_bridge.py` in this folder (FastAPI, HTTPX and pytest needed).

## License

MIT. See [LICENSE](LICENSE). Pairing, the Forge tab and the safety layer are by [bojrodev](https://github.com/bojrodev).
