// SPDX-License-Identifier: Apache-2.0
(() => {
  "use strict";
  const id = name => document.getElementById(name);
  const film = id("film"), pairs = id("pairs"), retakes = id("retakes");
  const scenes = [...document.querySelectorAll("[data-film]")];
  const translations = [...document.querySelectorAll("[data-fr]")];
  translations.forEach(el => { el.dataset.en = el.textContent; });
  const notes = [
    ["June has news for Leo. First takes, then Studio’s picks. Listen to June’s last line. Leo’s “How many lines?” stays the same.",
     "June a une nouvelle pour Leo. Après les premières prises, écoute la chute avec les choix de Studio. La question « How many lines? » reste identique."],
    ["Maya can’t find her phone. Here’s the final vertical scene. Open Lip sync or Close-up to compare the same audio.",
     "Maya cherche son téléphone. Voici la scène verticale finale. Ouvre Avant / après ou Gros plan pour comparer avec le même son."],
    ["Left, earlier timing. Right, revised timing. Same sound. Pause on a consonant with the buttons below.",
     "Ancien calage à gauche, nouveau à droite. Le son reste identique. Les boutons arrêtent la scène sur une consonne."],
    ["Watch the lower lip touch the teeth on “phone” and both lips meet on “me”. New timing on the right.",
     "Sur « phone », la lèvre inférieure touche les dents. Sur « me », les lèvres se rejoignent. Le nouveau calage est à droite."]
  ];
  const lines = [
    [0.0, "Ada", "Nice timing.", "Irony", "Ironie"],
    [3.222, "Ada", "You knew?", "Surprise", "Surprise"],
    [5.918, "Maya", "Sorry about that.", "Apology", "Excuse"],
    [9.345, "Louis", "C'est ma faute.", "Apology", "Excuse"],
    [12.927, "Louis", "On a gagné !", "Joy", "Enthousiasme"],
    [16.038, "Inès", "Tu me manques.", "Vulnerability", "Fragilité"],
    [19.475, "Ben", "What a surprise.", "Irony", "Ironie"]
  ];
  let fr = new URLSearchParams(location.search).get("lang") === "fr" || location.hash === "#fr";
  let selection = 0, stopAt = Infinity;
  const press = (el, value) => el.setAttribute("aria-pressed", String(value));
  const translate = () => {
    const lang = fr ? "fr" : "en";
    document.documentElement.lang = lang;
    translations.forEach(el => { el.textContent = el.dataset[lang]; });
    press(id("en"), !fr);
    press(id("fr"), fr);
    id("note").textContent = notes[selection][Number(fr)];
    id("more").href = "../index.html" + (fr ? "?lang=fr" : "");
    lines.forEach((line, i) => {
      id("lines").children[i].lastElementChild.textContent = line[3 + Number(fr)];
    });
  };
  const media = [film, pairs, retakes];
  media.forEach(item => item.addEventListener("play", () => {
    media.filter(other => other !== item).forEach(other => other.pause());
    id("status").textContent = "";
  }));
  const play = el => el.play().catch(err => {
    if (err.name !== "AbortError") id("status").textContent = fr
      ? "Lecture interrompue. Utilise les commandes du lecteur."
      : "Playback interrupted. Use the native controls to resume.";
  });
  const speed = rate => {
    film.playbackRate = rate;
    press(id("slow"), rate === 0.25);
  };
  scenes.forEach((button, i) => {
    press(button, i === selection);
    button.onclick = () => {
      selection = i;
      scenes.forEach((el, j) => press(el, i === j));
      film.pause();
      film.removeAttribute("poster");
      film.classList.toggle("tall", i !== 0);
      film.src = button.dataset.film + ".mp4";
      id("script").hidden = i !== 0;
      id("speed").hidden = i === 0;
      speed(1);
      translate();
      play(film);
    };
  });
  id("slow").onclick = () => speed(film.playbackRate === 1 ? 0.25 : 1);
  document.querySelectorAll("[data-frame]").forEach(button => {
    button.onclick = () => {
      film.pause();
      film.currentTime = (Number(button.dataset.frame) - 0.5) / 30;
    };
  });
  lines.forEach(([start, name, text], i) => {
    const row = document.createElement("button");
    row.dataset.pair = String(i);
    const speaker = document.createElement("small");
    speaker.textContent = name;
    row.append(speaker, text, document.createElement("small"));
    id("lines").append(row);
    row.onclick = () => {
      pairs.currentTime = start;
      stopAt = lines[i+1] ? lines[i+1][0] - 0.45 : Infinity;
      play(pairs);
    };
  });
  function highlight() {
    const current = lines.findLastIndex(line => line[0] <= pairs.currentTime);
    [...id("lines").children].forEach((el, i) => press(el, !pairs.paused && current === i));
  }
  pairs.ontimeupdate = () => {
    if (pairs.currentTime >= stopAt) pairs.pause();
    highlight();
  };
  pairs.onpause = () => { stopAt = Infinity; highlight(); };
  pairs.onplay = highlight;
  id("en").onclick = () => { fr = false; translate(); };
  id("fr").onclick = () => { fr = true; translate(); };
  translate();
})();
