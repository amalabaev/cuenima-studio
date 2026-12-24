/* Served directly from disk. Each waveform belongs to the matching WAV. */
(() => {
  "use strict";

  const byId = id => document.getElementById(id);
  const sounds = window.CUENIMA_AUDIO;
  const full = Boolean(sounds.turn);
  const lang = new URLSearchParams(location.search).get("lang");
  let french = lang === "fr" || (!lang && location.hash === "#fr");
  const t = pair => pair[Number(french)];
  const choose = (en, fr) => french ? fr : en;
  const fmt = n => n.toFixed(2).replace(".", choose(".", ",")) + " s";
  const player = byId("player");
  const film = full ? document.createElement("video") : null;

  // Dialogue lines are [role, recording transcript, English translation].
  const tenMinutes = [
    ["Inès", "Il nous reste encore dix minutes.", "We still have ten minutes."],
    ["Léo", "Et on fait quoi, alors ?", "So what do we do?"]
  ];
  const normal = ["Neutral reply", "Réponse neutre"];
  const partner = ["Inès + Léo", "Inès + Léo"];
  const steering = ["Steering", "Direction"];
  const guided = ["+ audio guide", "+ guide audio"];
  const chapters = [{
    tab: ["Emotion", "Émotion"],
    title: ["One line, six readings.", "Une phrase, six intentions."],
    script: [["Inès", "C’est toi qui as fait ça ?", "Did you do that?"]],
    tracks: [
      ["base", ["Qwen3-TTS", "Qwen3-TTS"], ["Base · 1.7B", "Base · 1,7B"]],
      ["smile", ["Smile", "Sourire"], steering],
      ["fragile", ["Fragility", "Fragilité"], steering],
      ["anger", ["Irritation", "Agacement"], guided],
      ["laugh", ["Laughter", "Rire"], guided],
      ["tears", ["Sobbing", "Sanglot"], guided]
    ],
    question: [
      "Imagine the same question after a surprise birthday party, then after a betrayal. Which voice would you cast for each scene?",
      "Imagine la question après un anniversaire surprise, puis après une trahison. Quelle prise choisirais-tu pour chaque scène ?"
    ],
    detail: [
      "These Studio renders share a synthetic voice and a random seed. Compare the unsteered Qwen baseline with smile and fragility to hear steering alone. The final three takes also use audio guides outside the Core SDK. Levels were adjusted for listening.",
      "Le Studio utilise la même voix de synthèse et la même graine aléatoire. Compare Qwen sans direction au sourire et à la fragilité pour isoler la direction. Les trois dernières prises ajoutent un guide audio absent du SDK Core. Les niveaux ont été ajustés pour l’écoute."
    ]
  }, {
    tab: ["Turning point", "Bascule"],
    title: ["From teasing to tenderness.", "Du rire à la tendresse."],
    script: [["Inès", "T’es bête… <em>Tu fais</em> quoi dimanche ? Tu passes, on le fait ensemble ?", "You’re silly… What are you doing on Sunday? Want to come over and do it together?"]],
    tracks: [
      ["take", ["First take", "Prise 1"], ["Inès", "Inès"]],
      ["turn", ["Second take", "Prise 2"], ["Inès", "Inès"]]
    ],
    question: [
      "Inès takes a risk and asks him over. When do you hear her drop the joke?",
      "Inès prend son courage à deux mains et l’invite chez elle. À quel moment cesse-t-elle de le taquiner ?"
    ],
    detail: [
      "Listen around “Tu fais” in the second take. The direction moves from laughter towards tenderness. These performances also use different random seeds, so several details can change together.",
      "Sur la deuxième prise, écoute le passage du rire à la tendresse autour de « Tu fais ». La graine aléatoire varie aussi d’une prise à l’autre. Plusieurs détails du jeu peuvent changer ensemble."
    ]
  }, {
    tab: ["Rhythm", "Rythme"],
    title: ["Same length, different pace.", "Même durée, deux rythmes."],
    script: [["Inès", "Arrête de faire cette tête, <em>regarde</em> un peu ce que je t’ai ramené.", "Stop making that face, look at what I brought you."]],
    tracks: [
      ["hurry", ["Speed up", "Accélération"], ["Inès", "Inès"]],
      ["slow", ["Slow down", "Ralenti"], ["Inès", "Inès"]]
    ],
    question: [
      "Which reading makes you more curious about the surprise?",
      "Quelle prise te donne le plus envie de découvrir la surprise ?"
    ],
    detail: [
      "Both clips last 2.96 seconds. The requested pace changes at “regarde” as Inès shifts from irritation to a shared joke.",
      "Les deux extraits durent 2,96 secondes. Le débit demandé change sur « regarde », quand Inès passe de l’agacement à la complicité."
    ]
  }, {
    tab: ["Whisper", "Chuchotement"],
    title: ["Can you keep a secret?", "Tu sais garder un secret ?"],
    script: tenMinutes,
    tracks: [["flat", normal, partner], ["hush", ["Whisper", "Voix basse"], partner]],
    question: [
      "If someone whispered this in your ear, how loudly would you reply?",
      "Si quelqu’un te murmurait ces mots à l’oreille, à quel volume lui répondrais-tu ?"
    ],
    detail: [
      "Inès whispers the same line in both clips. Léo answers first in his ordinary voice, then with a whispered delivery informed by her recording.",
      "On retrouve le même chuchotement d’Inès dans les deux extraits. Léo répond d’abord avec sa voix habituelle, puis à voix basse en s’appuyant sur la prise d’Inès."
    ]
  }, {
    tab: ["Enthusiasm", "Enthousiasme"],
    title: ["Is a smile contagious?", "Un sourire, ça se partage ?"],
    script: tenMinutes,
    tracks: [["plain", normal, partner], ["reply", ["Cheerful", "Enjoué"], partner]],
    question: [
      "Who sounds happiest about those extra ten minutes? Listen to how Léo lands the question.",
      "Qui se réjouit le plus de ces dix minutes de rab ? Écoute la façon dont Léo termine sa question."
    ],
    detail: [
      "The dialogue is identical to the whisper scene. Inès now sounds cheerful. Her take stays fixed while Léo’s second reading takes a cue from her voice.",
      "Même texte que dans la scène chuchotée, avec une Inès enjouée cette fois. Sa prise reste fixe. Dans le second extrait, Léo s’appuie sur le ton d’Inès pour lui répondre."
    ]
  }, {
    tab: ["Breath", "Souffle"],
    title: ["The pause before the answer.", "Juste avant la réponse."],
    script: [
      ["Mamie", "C’était quand, la dernière fois que vous vous êtes appelés, tous les deux ?", "When did the two of you last call each other?"],
      ["Léo", "Euh… à Noël ?", "Uh… Christmas?"],
      ["Inès", "À Noël, tu m’as envoyé un pouce bleu.", "For Christmas you sent a thumbs-up."]
    ],
    tracks: [
      ["hesitate", ["Hesitation", "Hésitation"], ["Léo", "Léo"]],
      ["sigh", ["With a sigh", "Avec soupir"], ["Léo", "Léo"]]
    ],
    question: [
      "Does Léo sound like he’s searching his memory or trying to dodge the question?",
      "Léo cherche-t-il dans ses souvenirs ou essaie-t-il d’esquiver la question ?"
    ],
    detail: [
      "The second mix adds a 680 ms sigh to Léo’s turn. It uses 465 ms of existing silence, extending the exchange by just 215 ms.",
      "Le deuxième montage ajoute un soupir de 680 ms à la réplique de Léo. Il occupe 465 ms du silence existant et rallonge la scène de 215 ms."
    ]
  }].slice(0, full ? 6 : 1);

  let chapter = 0;
  let current = -1;
  let queue = false;
  let animation;
  const rows = [];
  const active = () => chapters[chapter];
  const key = i => active().tracks[i][0];
  const icon = name => '<svg aria-hidden="true"><use href="#' + name + '"/></svg>';
  const status = () => {
    const busy = current !== -1;
    const label = busy ? choose("Stop", "Arrêter") : choose("Play all", "Tout écouter");
    byId("sequence").innerHTML = icon(busy ? "stop" : "play") + label;
    rows.forEach(({row, button}, i) => {
      const playing = i === current && !player.paused;
      const action = playing ? choose("Pause", "Pause") : choose("Play", "Écouter");
      const title = t(active().tracks[i][1]);
      row.classList.toggle("cued", current === i);
      button.querySelector(".circle").innerHTML = icon(playing ? "pause" : "play");
      button.setAttribute("aria-label", action + " · " + title);
    });
  };
  function progress(i, seconds) {
    const {wave, range} = rows[i];
    const duration = sounds[key(i)].time;
    const ratio = Math.min(1, seconds / duration);
    range.value = Math.round(ratio * 1000);
    range.setAttribute("aria-valuetext", fmt(seconds) + " / " + fmt(duration));
    wave.style.setProperty("--val", (ratio * 100).toFixed(1) + "%");
  }
  function tick() {
    if (current !== -1) progress(current, player.currentTime);
    if (!player.paused) animation = requestAnimationFrame(tick);
  }
  function stop() {
    cancelAnimationFrame(animation);
    player.pause();
    if (current !== -1) progress(current, 0);
    current = -1;
    queue = false;
    status();
  }
  function play(i, position, all = false) {
    byId("notice").textContent = "";
    if (film) film.pause();
    if (current !== i) {
      stop();
      player.src = "audio/" + key(i) + ".wav";
      current = i;
    }
    queue = all;
    if (position !== undefined) player.currentTime = position;
    player.play().catch(error => {
      if (error.name === "AbortError" || current !== i) return;
      stop();
      byId("notice").textContent = choose(
        "Couldn’t play this clip. Check the audio folder or try a different browser.",
        "Lecture impossible. Vérifie le dossier audio ou essaie un autre navigateur."
      );
    });
    status();
  }
  player.addEventListener("play", () => {
    cancelAnimationFrame(animation);
    tick();
    status();
  });
  player.addEventListener("pause", () => {
    cancelAnimationFrame(animation);
    status();
  });
  player.addEventListener("ended", () => {
    if (queue && current + 1 < rows.length) play(current + 1, 0, true);
    else stop();
  });
  byId("sequence").onclick = () => current === -1 ? play(0, 0, true) : stop();

  function makeTrack([name, title, note], i) {
    const {time, amps} = sounds[name];
    const row = document.createElement("div");
    row.className = "take";
    const bars = amps.map((amp, j) => {
      const height = Math.max(4, amp * .94);
      return "M" + (j * 4 + 2) + " " + (50 - height / 2) + "v" + height;
    }).join("");
    const path = cls => '<svg aria-hidden="true" class="' + cls + '" viewBox="0 0 ' +
      amps.length * 4 + ' 100" preserveAspectRatio="none"><path stroke="currentColor" ' +
      'stroke-width="2.55" stroke-linecap="round" d="' + bars + '"/></svg>';
    row.innerHTML = '<button class="toggle" type="button"><span class="circle"></span>' +
      '<span>' + t(title) + '<small>' + t(note) + '</small></span></button>' +
      '<div class="wave">' + path("field") + path("ink") +
      '<input type="range" min="0" max="1000" value="0"></div>' +
      '<div class="time">' + fmt(time) + '</div>';
    byId("takes").append(row);
    const button = row.querySelector("button");
    const wave = row.querySelector(".wave");
    const range = row.querySelector("input");
    rows.push({row, button, wave, range});
    progress(i, i === current ? player.currentTime : 0);
    button.onclick = () => {
      if (current === i && !player.paused) player.pause();
      else play(i, undefined, current === i && queue);
    };
    range.setAttribute("aria-label", choose("Seek", "Position") + " · " + t(title));
    range.addEventListener("input", () => {
      const seconds = time * range.valueAsNumber / 1000;
      progress(i, seconds);
      play(i, seconds);
    });
    range.addEventListener("click", () => {
      if (current !== i) play(i, time * range.valueAsNumber / 1000);
    });
    range.addEventListener("keydown", event => {
      if (["ArrowRight", "ArrowUp", "ArrowDown", "ArrowLeft"].includes(event.key)) {
        event.preventDefault();
        range.valueAsNumber += ["ArrowRight", "ArrowUp"].includes(event.key) ? 50 : -50;
        range.dispatchEvent(new Event("input"));
      }
    });
  }

  function changeChapter(i) {
    if (i === chapter) return;
    stop();
    if (film) film.pause();
    chapter = i;
    render();
  }
  if (full) {
    chapters.forEach((entry, i) => {
      const tab = document.createElement("button");
      tab.type = "button";
      tab.onclick = () => changeChapter(i);
      byId("chapters").append(tab);
    });
    film.controls = true;
    film.preload = "none";
    film.playsInline = true;
    film.poster = "cover.jpg";
    film.src = "showcase.mp4";
    film.addEventListener("play", stop);
    byId("screen").append(film);
    byId("film").hidden = byId("watch").hidden = false;
    if (!window.CUENIMA_DEMO_ONLY && location.protocol === "file:") {
      byId("studio").hidden = false;
      byId("studio").href = "../studio/index.html";
    }
  } else {
    byId("chapters").hidden = true;
  }

  const notes = document.querySelector(".notes");
  function render() {
    const entry = active();
    document.documentElement.lang = choose("en", "fr");
    const edition = choose("Listening room", "Salle d’écoute");
    document.title = "Cuenima Studio · " + edition;
    byId("edition").textContent = edition;
    byId("en").setAttribute("aria-pressed", !french);
    byId("fr").setAttribute("aria-pressed", french);
    byId("language").setAttribute("aria-label", choose("Language", "Langue"));
    byId("watch").innerHTML = "Film ↘";
    byId("title").textContent = t(entry.title);
    byId("chapters").setAttribute("aria-label", choose("Chapters", "Chapitres"));
    Array.from(byId("chapters").children).forEach((tab, i) => {
      tab.innerHTML = '<span>0' + (i + 1) + '</span>' + t(chapters[i].tab);
      if (i === chapter) tab.setAttribute("aria-current", "true");
      else tab.removeAttribute("aria-current");
    });
    byId("script").className = entry.script.length > 1 ? "dialogue" : chapter ? "long" : "";
    byId("script").innerHTML = entry.script.map(([role, line, translation]) =>
      '<div class="line"><div class="speaker">' + role + '</div>' +
      '<blockquote lang="fr">' + line.replaceAll(" ?", "\u202f?") + '</blockquote>' +
      (french ? "" : '<small lang="en">' + translation + '</small>') +
      '</div>'
    ).join("");
    const seconds = entry.tracks.reduce((sum, track) => sum + sounds[track[0]].time, 0);
    byId("count").textContent = entry.tracks.length + choose(" takes · ", " prises · ") + Math.round(seconds) + " s";
    rows.length = 0;
    byId("takes").replaceChildren();
    entry.tracks.forEach(makeTrack);
    byId("hint").textContent = choose(
      "Select a point on a waveform to listen from there.",
      "Clique sur une forme d’onde pour écouter à partir de ce point."
    );
    byId("listen").textContent = choose("Listen for", "À l’oreille");
    byId("question").textContent = t(entry.question);
    byId("method").textContent = choose("Behind the takes", "En coulisses");
    byId("detail").textContent = t(entry.detail);
    byId("notice").textContent = "";
    if (chapter) document.querySelector(".mixer").append(notes);
    else document.querySelector(".deck").after(notes);
    byId("film-title").textContent = choose("From voice to screen.", "De la voix à l’écran.");
    byId("film-copy").textContent = choose(
      "See the vocal experiments in motion, then meet Inès and Léo in a scene animated in Blender.",
      "Retrouve les essais de voix, puis Inès et Léo dans une scène animée sur Blender."
    );
    byId("studio").textContent = choose("Open Studio ↗", "Ouvrir le Studio ↗");
    byId("reel").href = choose("reel/index.html", "reel/index.html?lang=fr");
    byId("reel").textContent = choose("Watch the English scenes and compare voices →",
                                      "Voir les scènes en anglais et comparer les voix →");
    byId("offline").textContent = choose(
      "French synthetic voices · WAV 24 kHz",
      "Voix de synthèse françaises · WAV 24 kHz"
    );
    status();
  }
  byId("en").onclick = () => { french = false; render(); };
  byId("fr").onclick = () => { french = true; render(); };
  render();
})();
