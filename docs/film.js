(() => {
  const link = document.getElementById("film");
  const modal = document.getElementById("kino");
  const player = document.getElementById("player");
  const chapters = document.getElementById("kapitel");
  const details = chapters.closest("details");
  if (!modal.showModal) return;
  if (location.protocol === "file:") {
    const file = modal.querySelector(".film-save");
    file.removeAttribute("download");
    file.textContent = "MP4 öffnen ↗";
  }

  const scenes = [
    [0, "In Herdr steuerst du OpenCode und Codex über einen gemeinsamen Leitstand."],
    [5, "Mit ./hf startet die Meta. Die Beispielprojekte Rechnung und Kalender bekommen bei Bedarf eigene Projektleitungen. Git und Arbeitskopien bleiben getrennt."],
    [16, "Vor dem Start prüft die Factory CPU, Arbeitsspeicher, I/O und freien Platz."],
    [20, "Zwei Aufträge können gleichzeitig laufen. Brauchen beide dieselbe Datei, wartet der zweite."],
    [25, "Die Rollen legen Modell und Skills fest. Im Beispiel übernimmt Opus die Architektur, Sonnet die Entwicklung und Codex den Test."],
    [34, "Wie runden wir Beträge? Du entscheidest im Leitstand oder im GitHub-Issue und bestätigst den Neustart."],
    [40, "Im Beispiel sind 85 Prozent des Kontextfensters belegt. Der Leitstand sichert den Stand im Projekt. Du bestätigst den Wechsel zum lokalen Modell."],
    [48, "Test, Review und deine Abnahme gelten für denselben Commit. Du entscheidest, ob du den Patch übernimmst."],
    [56, "Mit ./hf demo --wahl 1 probierst du die Factory lokal mit simulierten KI-Rollen aus."],
  ];

  function play() {
    player.play().catch(() => {
      if (modal.open) player.focus();
    });
  }

  for (const [seconds, text] of scenes) {
    const row = document.createElement("li");
    const jump = document.createElement("button");
    const stamp = document.createElement("span");
    stamp.textContent = Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
    jump.append(stamp, text);
    jump.addEventListener("click", () => {
      details.open = false;
      modal.scrollTop = 0;
      player.currentTime = seconds;
      player.focus();
      play();
    });
    row.append(jump);
    chapters.append(row);
  }

  link.setAttribute("aria-haspopup", "dialog");
  link.setAttribute("aria-controls", modal.id);
  link.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button) return;
    event.preventDefault();
    modal.showModal();
    play();
  });
  function dismiss() {
    player.pause();
    details.open = false;
    modal.scrollTop = 0;
    if (location.hash === "#film") history.replaceState(null, "", location.href.split("#")[0]);
    modal.close();
    link.focus({preventScroll: true});
  }
  modal.querySelector(".film-close").addEventListener("click", dismiss);
  modal.addEventListener("cancel", event => {
    event.preventDefault();
    dismiss();
  });
  modal.addEventListener("click", event => {
    if (event.target === modal) dismiss();
  });
  function route() {
    if (location.hash === "#film") {
      if (!modal.open) modal.showModal();
    } else if (modal.open) dismiss();
  }
  window.addEventListener("hashchange", route);
  route();
})();
