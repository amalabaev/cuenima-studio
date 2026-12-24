# Cuenima Studio

[Watch the Blender scenes](https://amalabaev.github.io/cuenima-studio/reel/) · [Listen to 16 French samples](https://amalabaev.github.io/cuenima-studio/) · [Guide en français](https://github.com/amalabaev/cuenima-studio/blob/main/README.fr.md)

Pick a voice for each character. Compare up to four readings of a short reaction or change the acting direction on a word. Export separate tracks, subtitles and mouth cues to an editable cut-paper animation in Blender.

## Start with a local scene

**Public alpha.** Use 64-bit Python 3.11 on Windows 11 for the full application. The editor is in French. Demos and the included Blender example work without downloading speech models.

In PowerShell, choose a short writable destination. The example creates a new folder under the current directory.

```powershell
py -3.11 -m pip install "cuenima-studio==0.2.0a2"
py -3.11 -m cuenima_studio init .\Cuenima
py -3.11 -m cuenima_studio check --workspace .\Cuenima
py -3.11 -m cuenima_studio edit --workspace .\Cuenima
```

Open **Le gâteau de secours** and listen to the included dialogue. The command `cuenima-studio` is also available when the Python scripts directory is on your PATH. Use only workspaces you control. The launcher verifies original kit files. Extra files and downloaded models must come from trusted sources. Use a fresh workspace for each version.

## Generate new speech

Run `.\Cuenima\Start.cmd plan` to inspect download sizes before setup. Choose the French CPU preview with `.\Cuenima\Start.cmd cpu`. For directed French and English voices with Qwen3-TTS, run `.\Cuenima\Start.cmd gpu --profile bilingue`. The GPU option requires compatible NVIDIA hardware. Model downloads are separate. The kit already contains the matching Core engine.

[Installation and GPU requirements](https://github.com/amalabaev/cuenima-studio/blob/main/README.md) · [Blender 4.5 LTS extension and example](https://github.com/amalabaev/cuenima-studio/tree/main/blender) · [English alignment](https://github.com/amalabaev/cuenima-studio/blob/main/docs/CORE-STUDIO.md)

English timing is experimental. Studio labels estimates when alignment is unavailable. Review timing, pronunciation and voice identity before exporting.

## Package contents and rights

The package includes the launcher, editable Studio code, voice examples, controls and Blender source. The [video and listening archive](https://github.com/amalabaev/cuenima-studio/releases/download/v0.2.0-alpha.2/cuenima-studio-demos-0.2.0-alpha.2.zip) is separate. Open `demo/index.html` in the initialized folder for links to the online players.

The original launcher is Apache-2.0. Blender extension code uses GPL-3.0-or-later. Assets, voice controls, the pronunciation dictionary and model files have individual terms. See the [complete license guide](https://github.com/amalabaev/cuenima-studio/blob/main/LICENSING.md) and the notices included with the sources.

## En français

Pour utiliser le studio complet, choisis Windows 11 et Python 3.11 64 bits. La commande `init` extrait les sources dans un répertoire neuf ou vide. Ouvre ensuite `Start.cmd` depuis ce dossier. [Comparer les répliques et les bouches](https://amalabaev.github.io/cuenima-studio/reel/?lang=fr).
