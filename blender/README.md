# Cuenima Studio for Blender 4.5 LTS

Disable any previous version of the extension before enabling Cuenima Studio. Saved scene properties are retained. Use `bpy.ops.cuenima_studio` in Blender scripts.

[Français](README.fr.md) · [Detailed panel guide in French](extension/LISEZ-MOI.md) · [Provenance](PROVENANCE.md)

Build a vertical, editable scene from a timed French dialogue. The example **Les clés du vélo** follows Inès and Léo through seven lines. Léo says the same sentence twice, first stressing the verb, then the bicycle. You can watch the shift in his eyebrows and posture.

The example includes the finished stereo mix, timing data and subtitles. You can try it offline without the voice studio, model downloads or a prebuilt Blender project. The extension panel is in French.

## Build and install

Run these commands inside the `blender` folder with Python 3.11 or later. Both use the standard library.

```sh
python -B test_blender.py -v
python -B build.py
```

The default output is `../../dist/cuenima_studio-1.2.0.zip` relative to this folder, wherever you launch the script. To select a directory instead, run `python -B build.py --out-dir ./packages`. Building again replaces the ZIP of the same name. Keep the separate [example folder](example/) together for import.

In Blender, open **Edit → Preferences → Get Extensions**. Use the upper-right menu to choose **Install from Disk**. Select the ZIP unopened and make sure **Cuenima Studio** is enabled.

## Play the example

1. In the 3D Viewport, press **N** and open **Cuenima Studio**. Click **Ouvrir une création** and select `example/Bouches/timeline.json`.
2. Keep **Lieu du studio** for the hall background. Turn on **Jeu du corps** to see the word accents. Leave **Alterner les portraits** off to watch both faces at once.
3. Click **Nouveau plateau papier**. Blender opens a separate scene. Press **Space** in the viewport to play. Use **Numpad 0** for camera view and **Z → Material Preview** to see the drawings.
4. To try automatic cuts, turn on **Alterner les portraits** and create another paper stage. The camera follows one face at a time. To change the acting on an existing stage, toggle **Accentuer le regard** and click **Recaler cette scène**. Recalibration keeps the existing camera keys.

| What to watch | 24 fps | 30 fps |
|---|---|---|
| Léo stresses *prêté* (“lent”) | 43 | 54 |
| Léo stresses *vélo* (“bike”) | 130 | 162 |
| Léo shifts from doubt to fear on *coffre* | 195 | 243 |

The 24 fps scene runs for 257 frames. For 321 frames at 30 fps, open `example/Bouches/timeline-30.json` and create a new stage. The mix is the same. Save your scene in Blender when you want to keep the result.

## Check the files

The portable tests use the extension’s actual dialogue reader, check the mix and both timelines, verify expression changes and lip closures, and check the duration covered by the camera shots. They also build a temporary ZIP and compare all 66 entries with the source files. Installation, viewport playback and rendering require Blender.

The [extension code](extension/LICENSE) is GPL-3.0-or-later. The [artwork](extension/NOTICE) and the [example mix and dialogue](../LICENSING.md) are CC BY 4.0. Credit any included media you use when sharing a render. See [provenance](PROVENANCE.md) before redistributing them.
