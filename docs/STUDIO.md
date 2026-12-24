# Directing French dialogue in Cuenima Studio

[Guide de démarrage en français](STUDIO.fr.md) · [Original French manual](../studio/README.md) · [Credits and component terms](../studio/CREDITS.md)

For production in English, see [English mouth timing and short reactions](CORE-STUDIO.md). The walkthrough below covers the French preview and production tools.

Use the studio to write a short French dialogue, try the timing with five working voices, then direct and edit individual takes for animation. **The interface, sample scripts and voice controls are in French.** This guide gives each French label first so you can find it on screen. Keep the dialogue in French when following the examples.

## Start with a punchline

In *Le gâteau de secours* (The backup cake), Inès warns her brother quietly, then panics on *Cache* (“Hide”). Léo asks which cake. Mamie waits 780 milliseconds before revealing that she heard everything.

**To explore without installing anything**, open [the cake scene](../studio/output/Jeu-vocal/studio.html#gateau) from your extracted copy. On GitHub, download the project and open the local HTML file in a browser. Expand **Distribution** (Cast) to hear ten recorded voice portraits. **Ouvrir un texte** (Open a script) loads [Exemple-jeu.json](../studio/Exemple-jeu.json) or [Exemple.json](../studio/Exemple.json). Edit a line, then use **Enregistrer le texte** (Save the script). The file-based editor plays the supplied examples. To hear your edits, start a local session below.

**For your first spoken scene**, use Windows 11 x64 and CPython 3.11 x64 with the `py` launcher. Keep the entire project in a short, permanent local path such as `E:\PS`. Allow 3 GiB free. The first CPU setup downloads about 540.4 MB and occupies about 801 MB once installed.

1. From the project root, open **Start.cmd**, choose **3 · Set up or open the CPU preview** and approve the first download. Alternatively, double-click `studio\Demarrer la maquette.cmd` (Start the CPU preview), which downloads missing components on first launch. Leave the command window open and use the browser tab it launches. The **Local · version légère** badge identifies the CPU session. If you want to verify the kit first, use the [offline checks](#check-the-kit-offline).
2. In **Reprendre un exemple…** (Load an example), choose **Le gâteau de secours**. Click **Écoute rapide** (Quick listen) and listen through the last line.
3. On the third line, spoken by Mamie, expand **Réglages de jeu et d’espace** (Performance and space). Change **Délai avant (ms)** (Delay before the line) from `780` to `200`. Play **Écoute rapide** again. Listen for the shorter pause before *Le mien*. The field is in milliseconds. The corresponding `gap` in the JSON is in seconds, so `200` becomes `0.2`.
4. Click **Exporter la maquette** (Export the draft), then **Ouvrir le dossier** (Open folder). Keep the whole export under `studio/output/Jeu-vocal/Maquettes/`. Open `Mix.wav` to check what you saved. Reopen `Scene.json` with **Ouvrir un texte** to restore the script, working voices and reading variant.

Use **Voix de travail · sur processeur** (Working voices on CPU) to change a voice and **Lecture** (Reading) to try another variant. Unchanged takes can come from cache. Pocket’s five voices let you judge words, entrances and pacing. Pocket uses its own profiles, separate from the ten production portraits. A change of Qwen emotion or phrasing may only become audible in a production render.

**Retrouver une écoute récente** (Find a recent preview) lists up to 24 completed sessions still in the local cache. Pick a date, listen and choose **Exporter cette écoute** (Export this preview) to keep it. **Rouvrir le texte** (Reopen script) restores the writing and preview settings. Imported audio and reused production takes remain audible in the original mix. A script file alone cannot restore those recordings.

## Choose a setup

| What you want to do | What to prepare |
| --- | --- |
| Write, save a script, hear portraits and sample performances | Extracted project and a browser |
| Try dialogue and export a draft with provisional mouth cues | Standalone CPU preview above |
| Use the production editor, get performance and timing suggestions, add WAVs | Production packages |
| Synthesize CPU previews within the production editor | Production packages plus the optional Pocket add-on |
| Generate final voices or align recordings for animation | Production packages, appropriate models and a compatible NVIDIA GPU |

The two native launchers are both inside **`studio/`**, beside `controle_kit.py`. Use that location even if an older screen mentions `Jeu-vocal`. Keep `.analyse` and `output` together. Close one session with **Fermer le studio** (Close studio) before opening the other or installing components. A file tab opened earlier stays in writing mode. Use the local address opened by the launcher.

The kit includes scripts, fictional references, the French Vox reading adapter and performance directions. Installers fetch the selected libraries and base models separately. The machine supplies the driver. Writing, synthesis, alignment and editing run locally.

### Project launcher

Use `.\Start.cmd` in PowerShell at the **project root** for the English menu or `.\Start.cmd --fr` for the French menu. The editor itself stays in French. The following shortcuts are alternatives to the manual commands below.

| Command from the project root | What it does |
| --- | --- |
| `.\Start.cmd demo` | Open the bundled demos |
| `.\Start.cmd edit` | Open the file-based editor |
| `.\Start.cmd check` | Run both offline kit checks |
| `.\Start.cmd plan --profile rapide` | Show the CPU, package and selected GPU download sizes offline |
| `.\Start.cmd cpu` | Verify the kit and set up or launch the CPU preview |
| `.\Start.cmd gpu --profile rapide` | Verify the kit and set up or launch directed Qwen synthesis |

Use `--install-only` with `cpu` or `gpu` to stop before opening the local server. The launcher’s `--profile` uses English spelling. The native model preparer uses `--profil`. If you have already installed a component with the launcher, skip the corresponding manual installation.

## Check the kit offline

The following are native PowerShell commands, independent of the project’s installation assistant. Start in the project root, then enter `studio` **once**. All later blocks start in `studio`. Run commands one at a time and check the result before continuing.

~~~powershell
Set-Location -LiteralPath .\studio
py -3.11 -I -S -B -X utf8 controle_kit.py
py -3.11 -I -S -B -X utf8 controle_v2.py
~~~

The first check compares the listed files with `SHA256SUMS.txt`. The second checks the 26 performance directions and tests suggestions and preview preparation on both examples without loading a speech engine. Extra files, drivers, model weights and artistic quality are outside these tests. Hashes detect changes relative to the supplied manifest. They cannot establish who supplied the kit.

### Native CPU commands

The first command shows the offline plan. The second downloads missing software for a new CPU setup and stops before launch. The last two check an installed copy and start it, respectively. The CPU launcher combines setup when needed with startup.

~~~powershell
$cpu = '.analyse\jeu-vocal\atelier2\legere\demarrer.py'
py -3.11 -I -S -B -X utf8 $cpu --plan
py -3.11 -I -S -B -X utf8 $cpu --installer --sans-lancer
py -3.11 -I -S -B -X utf8 $cpu --verifier
py -3.11 -I -S -B -X utf8 $cpu
~~~

For a fully local install, replace the installation line with the following command. Supply all 31 verified wheels and a complete Pocket directory containing the model, tokenizer, five profiles and `lib`.

~~~powershell
py -3.11 -I -S -B -X utf8 $cpu --installer --sans-lancer --roues 'E:\Roues' --pocket 'E:\PocketFR'
~~~

The [CPU guide](../studio/.analyse/jeu-vocal/atelier2/legere/GUIDE.md) describes the private environment. Startup rechecks installed files and can take a minute on a busy disk.

## Prepare production

### Install the common packages

Allow at least 12 GiB free for package installation. Plan for about 30 GiB for the `studio` profile or 35 GiB for `tout`, plus your creations. The production package set includes PyTorch with CUDA libraries, even if you only want the production editor for now. The standalone CPU launcher has a separate, smaller environment.

Read the [preparation notes](../studio/.analyse/jeu-vocal/distribution_base/LIRE-MOI.md) and [version and source inventory](../studio/.analyse/jeu-vocal/distribution_base/INVENTAIRE.md). These two plans use no network.

~~~powershell
$prep = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $prep paquets
py -3.11 -I -S -B -X utf8 $prep modeles --profil studio
~~~

Use `paquets --installer` only in a fresh production environment. It downloads about 3.44 GB from PyPI and PyTorch and builds the Python `sox` package from source. The second command verifies the installed packages offline.

~~~powershell
py -3.11 -I -S -B -X utf8 $prep paquets --installer
py -3.11 -I -S -B -X utf8 $prep verifier --paquets-seuls
~~~

Start the production editor with **Demarrer le studio.cmd** (Start the studio), or run the following in PowerShell. Keep the terminal open. **Local · installation partielle** (Partial installation) can appear before all optional engines are present.

~~~powershell
& '.\Demarrer le studio.cmd'
~~~

### Add CPU previews inside production

This separate Pocket add-on is optional. Close the studio first. Use the production interpreter from `studio`, then run the module from `.analyse\jeu-vocal` so its imports resolve. This plan is offline.

~~~powershell
$python = (Resolve-Path -LiteralPath '.analyse\voix-locales\env\Scripts\python.exe').Path
Push-Location -LiteralPath '.analyse\jeu-vocal'
& $python -B -X utf8 -m atelier2.esquisse.installer --telecharger --simuler
Pop-Location
~~~

The next installation downloads up to 265.6 MB from Kyutai and PyPI. Pocket TTS 4.0.1 and NumPy 2.2.6 stay in the add-on’s private dependencies. For a complete local source, replace `--telecharger` with `--depuis 'E:\PocketFR'`. Use the seven files and `lib` described above. Check for `"pret": true` and `"integrite": true` in the final diagnostic.

~~~powershell
Push-Location -LiteralPath '.analyse\jeu-vocal'
& $python -B -X utf8 -m atelier2.esquisse.installer --telecharger
& $python -B -X utf8 -m atelier2.esquisse --diagnostic --complet
Pop-Location
~~~

Reopen the production launcher and try the cake example. If every line already has a WAV, you can preview the recordings without Pocket. See [Pocket voice credits](../studio/.analyse/jeu-vocal/atelier2/esquisse/ORIGINES.md).

### Choose models and render a take

Production synthesis needs an NVIDIA GPU supporting BF16 and a CUDA 12.8-compatible driver with `nvidia-smi` available. Run one render at a time. The supervisor checks memory, temperature and elapsed time. The installation profiles below are cumulative. Sizes cover models and configurations, in decimal GB, in addition to the common packages.

| Profile | Modes added in **Mode de génération** (Generation mode) | Download |
| --- | --- | ---: |
| `rapide` | **Une prise rapide** (One quick take) and **Jeu dirigé · Qwen** (Directed performance), Qwen Base and French alignment | 5.81 GB |
| `bilingue` | Qwen Base with French and English alignment in Core mode | 6.18 GB |
| `qwen` | **Qwen seul** (Qwen only) with the dialogue director | 9.89 GB |
| `studio` | **VoxCPM2 adapté** (Adapted VoxCPM2), **Distribution mixte** (Mixed cast) and **Répétition complète** (Full rehearsal) | 14.85 GB |
| `tout` | **Inventer une voix** (Design a voice) with VoiceDesign, including both aligners | 19.06 GB |

Set the profile once to match your choice. The download command contacts the pinned model repositories. The verification command reads local files. Even Vox-only mode uses Qwen for voice checks, so choose at least `studio` for Vox.

~~~powershell
$prep = '.analyse\jeu-vocal\distribution_base\preparer.py'
$profileName = 'rapide'
py -3.11 -I -S -B -X utf8 $prep modeles --profil $profileName --telecharger
py -3.11 -I -S -B -X utf8 $prep verifier --profil $profileName
~~~

Start **Demarrer le studio.cmd**, open `Exemple-jeu.json`, select **Jeu dirigé · Qwen** and click **Créer les voix** (Generate voices). In **Prises et montage** (Takes and editing), listen to the start and end of every line, then the exchange. Strong directions can change words, speed or voice identity. Check the turn on *Cache* by ear. Reduce intensity and retry a single line if necessary. The Vox-only mode cannot apply the Qwen emotion palette.

## Direct a performance

### Change emotion on a word

In **Écriture** (Writing), cast Inès as **Conversation · souple** and enter *Arrête de faire cette tête, regarde un peu ce que je t’ai ramené.* She is annoyed at first, then lets her friend in on a surprise.

1. Open **＋ Émotion** (Add emotion), or the button showing the current direction. Click **Écouter les émotions** (Hear emotions). The 156 selected samples cover 26 directions, two phrases and three voices. The same direction can sound different with your words and cast.
2. Set **Au départ** (At the start) to **Agacement** (Annoyance), **À la fin** (At the end) to **Complicité** (Shared amusement), and **Intensité** (Intensity) to `60`. Under **Sur quels mots ?** (On which words?), enter `regarde`. The word or phrase should occur exactly once.
3. Open **Phrasé** (Phrasing), check **Changer de débit au repère** (Change pace at the cue), then compare **Accélérer** (Speed up) and **Ralentir** (Slow down). Zero leaves the rhythm to the voice. The controls influence pitch, projection and pace during generation. They cannot guarantee a duration. The studio reduces combined extremes to help preserve the voice.
4. Generate in **Jeu dirigé · Qwen**. Listen on both sides of *regarde* in context. The transition point is estimated before synthesis. If the timbre changes abruptly or syllables blur, lower the intensity and try another take.

Phrasing is calibrated for **Conversation**, **Proximité** and **Mamie**. A saved performance model or an overlapping listening cue can disable it. Clear that setting or use **Tout à zéro** (Reset all) before changing to an incompatible voice. The free-text **Jeu** (Acting note) and numeric controls serve different purposes. **Suggérer un jeu** (Suggest a performance) offers a starting point. Compare it with the original by ear.

### Let the next speaker react

Select a different character’s reply immediately after a Qwen take by one of the three calibrated voices. Under **Rejouer la réplique** (Retake the line), expand **Réagir à la voix de…** (React to the voice of…). Listen to the previous line’s ending. The studio may suggest how it sounds or leave the choice open. A tremor can sound like laughter or anxiety. Choose the interpretation yourself when needed.

Try one of the three responses. **Essayer aussi le délai proposé dans le montage** (Also try the suggested delay) is optional. Selecting a response prepares settings. **Créer une nouvelle interprétation** (Create another performance) renders the retake in a copy. Imported WAVs and personal performance models are excluded from this analysis. Changing the room affects the mix while keeping the intended performance.

### Add a breath or laugh without regenerating speech

Try a two-part line for Léo such as *Euh… à Noël ?* In **Prises et montage**, open **Souffle et rire** (Breath and laughter). Pick **Soupir** (Sigh) and **Dans une pause** (In a pause). Compare **Dans l’échange** (In context) with **Avant** (Before). Lower **Niveau du geste** (Gesture level) if it masks the other speaker.

The five choices are a short breath, inhale, sigh, restrained laugh and small laugh. Each of the three Qwen portraits has one synthetic sample per gesture. Repetition can be conspicuous. The studio uses available silence first, preserves the words and reports any extra time or unsuitable pause. Try **Avant les mots** (Before the words) or **Après les mots** (After the words) if needed. Imported audio, an interjection already timed over another line and a Pocket draft cannot receive a gesture. Save a copy to keep the edit.

## Recordings, alternate takes and timing

### Bring your own WAVs

Use **＋ WAV** (Add WAV) on the matching line. Keep one voice per file and retain your originals. Supply a complete RIFF/WAVE file with these properties.

| Property | Accepted |
| --- | --- |
| Channels and sample rate | Mono or stereo, 8–96 kHz |
| Duration and file size | 0.15–24 seconds, maximum 24 MiB per line |
| Encoding | Integer PCM at 8, 16, 24 or 32 bits, or floating point at 32 or 64 bits |

The studio prepares a 48 kHz mono copy for editing. Imported WAVs replace synthesis on their lines. They are excluded from voice design and training. A text export contains no audio. A final production render still needs GPU-based French alignment even when every line is recorded. In that case, after the production packages, the following commands obtain just the alignment model (about 1.26 GB) and verify it. Only the first command downloads files.

~~~powershell
$prep = '.analyse\jeu-vocal\distribution_base\preparer.py'
py -3.11 -I -S -B -X utf8 $prep modeles --modeles ctc --telecharger
py -3.11 -I -S -B -X utf8 $prep verifier --modeles-seuls --modeles ctc
~~~

### Compare readings

- **Prise expressive Vox** (Expressive Vox take) adds a performance under **Réglages de jeu et d’espace**. **Monter en intensité** (Build intensity) increases the direction’s influence over the line. Use a mode containing VoxCPM2 and leave **Jeu mémorisé** (Saved performance) empty.
- **Essais contrastés Vox** (Contrasting Vox takes) adds two expressive alternatives for manual selection. Listen for missing words, stray sounds after speech, changes of character and continuity with the previous line. A pronunciation spelling may be used for synthesis, for instance for *qui as fait*. The script keeps its original wording.
- To carry one thought across two adjacent lines by the same character, set **Même souffle** (Same breath) on the second line to **Ajouter une prise continue** (Add a continuous take). The studio also keeps the separate readings. It looks for a quiet point to split the joint take. Choose a variant marked **continue** (Continuous) and click **Lier les deux** (Link both). With no explicit delay, the shared pause is reused within editing limits. You can replace either half or adjust the gap. Changing either text regenerates both parts.
- To catch a drifting accent, choose **Un seul rôle** (One role). **Avant** plays the last saved takes. **Mes choix** (My selections) plays your current choices. **Ajuster** (Adjust) locates the line you hear. Solo playback shortens pauses and evens out levels. Check the saved **Mix** afterward.

### Place an interjection

Write a short reply, such as *Ouais.*, immediately after the other character’s line. In **Signe d’écoute après…** (Listening cue after…), enter a word or phrase unique to the preceding line. Try `30` in **Décalage du signe (ms)** (Cue offset). If the reaction is too long or alignment is uncertain, it follows the previous sentence instead. Check the explanation in the edit.

After the first render, **Réactions du partenaire** (Partner reactions) suggests moments for a glance or a brief *mm*. **Dans un silence uniquement** (Only in a pause) checks the actual pause against the takes. It may substitute a shorter variant without stretching it. Locked takes take priority. Decide whether the listener is actually visible in the shot.

### Save, compare and reopen

**Enregistrer une copie** (Save a copy) keeps the original creation intact. Adjust delays, gain and location using the existing takes. **Actualiser ce montage** (Update this edit) saves in place and archives the previous version in `Versions`. With a newly imported line, look for **Créer une copie avec les WAV** (Create a copy with WAVs).

For a blind comparison, first save both edits. Open **Faire écouter deux versions à l’aveugle** (Blind comparison), select the versions and choose **Voix seules** (Voices only) or **Mix complet** (Full mix). **Créer la page d’écoute** (Create listening page) builds a self-contained HTML file with both audio tracks, including any imported voices in them. Nothing is sent automatically. Share only material you intend others to hear. **Lire les avis reçus** (Read returned reviews) collects the listeners’ JSON answers.

Use **Mes créations** (My creations) to reopen a production. Keep the working copy’s `.analyse` and `output` directories and your original WAVs together. Keep an untouched copy of the release separately. Scripts can travel between installations that have the same voices and any referenced local performance assets. A script alone cannot move a full edit.

With profile `tout`, use **Inventer une voix** to describe a fictional character and supply a line of at least seven words. **Créer quatre voix** (Generate four voices) auditions two Qwen and two VoxCPM2 readings. **Ajouter et attribuer au rôle** (Add and assign to role) adds the voice to your local cast. The local server builds the cast list in memory. Open the production session to use your new voice. The file-based editor keeps its original portraits.

## Deliver audio and animation cues

Look under `studio/output/Jeu-vocal/Creations/` for production folders and `studio/output/Jeu-vocal/Maquettes/` for drafts. Click **Ouvrir le dossier** to find the exact one. Keep the complete folder.

| File or folder | Use |
| --- | --- |
| `Mix.wav` | Playback master and timing reference |
| `Voix.wav` | Dry voices together |
| `Pistes/` | Individual character tracks aligned to the scene start |
| `Dialogue.srt` | Subtitles |
| `Bouches/` | Mouth cues and Blender import materials |
| `Scene.json` in a draft | Script, working voices and reading variant |

In Blender, match the scene frame rate to `Bouches/timeline.json` (normally 24 fps) or use `Bouches/timeline-30.json` for 30 fps when present. The [Blender import notes](../studio/.analyse/jeu-vocal/calage_blender/LISEZ-MOI.md) explain the included `import_blender.py`. Its importer creates a separate cue scene. Load the sound and connect your own characters and artwork separately. Supply Blender yourself. Check lip closures, overlaps and off-screen speakers by eye, especially for draft timing.

## Optional listening checks

Install the production packages and close the studio. The following CPU checks are independent of the standalone Pocket preview. The plan and verification are offline. Installation downloads up to 204.7 MB in total, plus package metadata. Allow 500 MB free for temporary work.

~~~powershell
$checks = '.analyse\jeu-vocal\atelier2\outils_ecoute\installer.py'
py -3.11 -I -S -B -X utf8 $checks --plan
py -3.11 -I -S -B -X utf8 $checks --installer
py -3.11 -I -S -B -X utf8 $checks --verifier
~~~

Append the same selection to each option to limit the set, for example `--installer ced wespeaker`. **`ced`** flags events such as laughter or whispering. **`wespeaker`** compares a synthetic take with the fictional voice reference. **`whisper`** retranscribes uncertain Qwen words without seeing the expected text. Basic cues remain available without these models. Strong acting can trigger warnings, so play the passage before discarding it. See the [listening checks guide](../studio/.analyse/jeu-vocal/atelier2/outils_ecoute/GUIDE.md).

## If something goes wrong

| Symptom | What to check |
| --- | --- |
| No quick-listen controls | Use the launcher’s local tab. A `file:` tab only opens the writing interface. |
| Windows error 206, or a broken environment after a move | Back up creations and originals. Extract a clean copy to a shorter, permanent path and reinstall there. |
| PowerShell cannot find `py` | Install the launcher with CPython 3.11 x64. For native Python commands you can replace `py -3.11` with `& 'E:\Python311\python.exe'` using your actual path. |
| A setup was interrupted | Retry the CPU setup or the same model download. For a partly populated production package environment, preserve the logs and start from a clean copy. The package installer refuses to overwrite it. |
| Missing models or an inactive render button | Select the installed mode, check the matching profile, and look for incompatible line settings. A working CPU preview does not establish GPU readiness. |
| Draft export unavailable after an edit | Run **Écoute rapide** again so the preview matches the displayed script, or export a completed session from history. |

The initial release’s render trials used weights already on the reference machine. Installer tests, offline kit checks and a complete download and render on another machine are separate tests. After use, your copy can contain imports, creations, logs and caches. Review the [component notices](../studio/CREDITS.md) before redistributing any files.
