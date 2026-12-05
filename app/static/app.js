function loaderHtml(message) {
  return `<div class="loader" role="status"><i aria-hidden="true"></i><span>${message}</span></div>`;
}

function setBusy(id, busy) {
  const btn = document.getElementById(id);
  if (btn) btn.disabled = busy;
}

function riskClass(niveau) {
  if (niveau === "Élevé") return "risk-high";
  if (niveau === "Moyen") return "risk-mid";
  return "risk-low";
}

function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getBugType(data) {
  if (data && data.type_bug) return data.type_bug;
  const niveau = String((data && data.niveau_risque) || "").toLowerCase();
  if (niveau.includes("élev") || niveau.includes("eleve") || niveau.includes("moyen")) {
    return "Risque logique ou cas aux bornes";
  }
  return "Aucun bug détecté";
}

function getBugDetail(data) {
  if (data && data.detail_bug) return data.detail_bug;
  const niveau = String((data && data.niveau_risque) || "").toLowerCase();
  if (niveau.includes("élev") || niveau.includes("eleve") || niveau.includes("moyen")) {
    return "Défaut potentiel identifié ; vérifier les conditions limites et la gestion des erreurs.";
  }
  return "Aucun motif critique ni signal de défaut majeur identifié.";
}

function renderSinglePrediction(data, fallbackFilename = "snippet.py") {
  const nomAffiche =
    (data.fichier && data.fichier !== "snippet.py" ? data.fichier : null) ||
    (data.nom_fichier && data.nom_fichier !== "snippet.py" ? data.nom_fichier : null) ||
    fallbackFilename;
  const pct = ((Number(data.probabilite_bug) || 0) * 100).toFixed(1);
  const bugType = escapeHtml(getBugType(data));
  const bugDetail = escapeHtml(getBugDetail(data));

  const level = riskClass(data.niveau_risque);
  const step = { "risk-low": 1, "risk-mid": 2, "risk-high": 3 }[level];
  const value = Math.min(100, Math.max(0, Number(pct)));

  return `
    <article class="report">
      <header class="report-head">
        <span class="report-check" aria-hidden="true">✓</span>
        <div>
          <h3>Rapport d'analyse</h3>
          <p>${escapeHtml(nomAffiche)}</p>
        </div>
      </header>

      <div class="report-score">
        <div class="gauge" role="img" aria-label="Probabilité de bug : ${pct}%">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            <circle class="gauge-track" cx="60" cy="60" r="52" />
            <circle class="gauge-value" cx="60" cy="60" r="52" pathLength="100" style="--value:${value}" />
          </svg>
          <div class="gauge-text"><strong data-count="${value}">${pct}%</strong><span>Probabilité de bug</span></div>
        </div>

        <div class="level">
          <span class="report-label">Niveau de risque</span>
          <strong>${escapeHtml(data.niveau_risque || "N/A")}</strong>
          <div class="level-scale" aria-hidden="true">
            ${["Faible", "Moyen", "Élevé"]
              .map((name, i) => `<div class="${i < step ? "on" : ""}"><i></i><small>${name}</small></div>`)
              .join("")}
          </div>
        </div>
      </div>

      <div class="report-row">
        <span class="report-label">Type de bug</span>
        <h4>${bugType}</h4>
      </div>
      <div class="report-row">
        <span class="report-label">Détail</span>
        <p>${bugDetail}</p>
      </div>
    </article>
  `;
}

window.addEventListener("DOMContentLoaded", () => {
  // Navigation entre les 4 onglets
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      
      const target = document.getElementById(btn.dataset.tab);
      if (target) target.classList.add("active");
    });
  });

  const codeTextarea = document.getElementById("snippet-code");

  // Onglet 1 : Analyse d'un scénario / snippet
  document.getElementById("btn-analyze-snippet")?.addEventListener("click", async () => {
    const box = document.getElementById("snippet-result");
    const contenu = codeTextarea ? codeTextarea.value : "";
    if (!contenu.trim()) {
      codeTextarea?.focus();
      return;
    }

    if (box) {
      box.classList.remove("hidden");
      box.innerHTML = loaderHtml("Analyse du code en cours…");
    }
    setBusy("btn-analyze-snippet", true);
    try {
      const res = await fetch("/predict/snippet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nom_fichier: "snippet.py",
          contenu: contenu
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      if (box) box.innerHTML = renderSinglePrediction(data, "snippet.py");
    } catch (err) {
      if (box) box.innerHTML = `<div class="risk-banner risk-high">Erreur : ${escapeHtml(err.message)}</div>`;
    } finally {
      setBusy("btn-analyze-snippet", false);
    }
  });

  // Onglet 2 : Upload d'un fichier .py
  document.getElementById("btn-analyze-file")?.addEventListener("click", async () => {
    const input = document.getElementById("py-file-input");
    const box = document.getElementById("file-result");
    if (!input || !input.files.length) return;
    const selectedFile = input.files[0];

    if (box) {
      box.classList.remove("hidden");
      box.innerHTML = loaderHtml("Analyse du fichier en cours…");
    }
    const form = new FormData();
    form.append("file", selectedFile);
    setBusy("btn-analyze-file", true);
    try {
      const res = await fetch("/predict/file", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      if (box) box.innerHTML = renderSinglePrediction(data, selectedFile.name);
    } catch (err) {
      if (box) box.innerHTML = `<div class="risk-banner risk-high">Erreur : ${escapeHtml(err.message)}</div>`;
    } finally {
      setBusy("btn-analyze-file", false);
    }
  });

  // Onglet 3 : Analyse d'un dépôt Git local
  document.getElementById("btn-analyze-git")?.addEventListener("click", async () => {
    const pathInput = document.getElementById("git-path-input");
    const box = document.getElementById("git-result");
    if (!pathInput || !box) return;

    box.classList.remove("hidden");
    box.innerHTML = loaderHtml("Analyse du dépôt Git en cours…");
    setBusy("btn-analyze-git", true);
    try {
      const res = await fetch("/predict/git", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chemin_depot: pathInput.value })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      const rows = (data.predictions || [])
        .map(
          (p) => `
          <tr>
            <td>${escapeHtml(p.fichier || p.nom_fichier || "-")}</td>
            <td>${((Number(p.probabilite_bug) || 0) * 100).toFixed(1)}%</td>
            <td>${escapeHtml(p.niveau_risque || "-")}</td>
            <td>${escapeHtml(getBugType(p))}</td>
            <td>${escapeHtml(getBugDetail(p))}</td>
            <td>${p.metriques?.cyclomatic_complexity ?? "-"}</td>
            <td>${p.metriques?.commit_count ?? "-"}</td>
            <td>${p.metriques?.bugfix_commit_count ?? "-"}</td>
          </tr>`
        )
        .join("");
      box.innerHTML = `
        <p style="margin-bottom: 16px;"><strong>Total fichiers analysés :</strong> ${data.total_analyses} — <strong>À risque élevé :</strong> ${data.fichiers_a_risque}</p>
        <table>
          <thead>
            <tr>
              <th>Fichier</th>
              <th>Probabilité</th>
              <th>Risque</th>
              <th>Type de bug</th>
              <th>Détail</th>
              <th>Complexité</th>
              <th>Commits</th>
              <th>Bugfix</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      `;
    } catch (err) {
      box.innerHTML = `<div class="risk-banner risk-high">Erreur : ${escapeHtml(err.message)}</div>`;
    } finally {
      setBusy("btn-analyze-git", false);
    }
  });

});

/* ========== Éditeur style VS Code (coloration Python) ========== */
window.addEventListener("DOMContentLoaded", () => {
  const area = document.getElementById("snippet-code");
  const layer = document.getElementById("code-highlight");
  const gutter = document.getElementById("code-gutter");
  if (!area || !layer || !gutter) return;

  // Ordre : commentaire, chaîne, nom après def/class, mot-clé, builtin, nombre, appel
  const TOKENS = /(#.*)|((?:\b[rRbBuUfF]{1,2})?(?:"""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?))|(\b(?:def|class)\b)([ \t]+)(\w+)|\b(False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b|\b(int|str|float|bool|list|dict|set|tuple|len|range|print|enumerate|isinstance|sum|min|max|abs|open|zip|map|filter|sorted|super|self)\b|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_]\w*)(?=\()/g;

  const span = (cls, text) => `<span class="tk-${cls}">${escapeHtml(text)}</span>`;

  function highlight(code) {
    let html = "";
    let last = 0;
    for (const m of code.matchAll(TOKENS)) {
      html += escapeHtml(code.slice(last, m.index));
      const [all, com, str, defKw, space, defName, kw, builtin, num, fn] = m;
      if (com) html += span("com", com);
      else if (str) html += span("str", str);
      else if (defKw) html += span("def", defKw) + space + span("fn", defName);
      else if (kw) html += span(/^(True|False|None|def|class|and|or|not|in|is)$/.test(kw) ? "def" : "kw", kw);
      else if (builtin) html += span("bi", builtin);
      else if (num) html += span("num", num);
      else if (fn) html += span("fn", fn);
      last = m.index + all.length;
    }
    return html + escapeHtml(code.slice(last));
  }

  function syncScroll() {
    layer.scrollTop = area.scrollTop;
    layer.scrollLeft = area.scrollLeft;
    gutter.scrollTop = area.scrollTop;
  }

  function updateCursor() {
    const before = area.value.slice(0, area.selectionStart).split("\n");
    document.getElementById("ide-cursor").textContent =
      `Ln ${before.length}, Col ${before[before.length - 1].length + 1}`;
  }

  function render() {
    layer.firstElementChild.innerHTML = highlight(area.value) + "\n";
    gutter.firstElementChild.textContent =
      area.value.split("\n").map((_, i) => i + 1).join("\n");
    // La hauteur suit le nombre de lignes : pas de scroll vertical
    area.closest(".ide-body").style.height =
      `${area.value.split("\n").length * 22 + 32}px`;
    syncScroll();
    updateCursor();
  }

  area.addEventListener("input", render);
  document.getElementById("btn-clear")?.addEventListener("click", () => {
    area.value = "";
    render();
    document.getElementById("snippet-result")?.classList.add("hidden");
    area.focus();
  });
  area.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      document.getElementById("btn-analyze-snippet")?.click();
    }
  });
  area.addEventListener("scroll", syncScroll);
  ["keyup", "click", "select"].forEach((e) => area.addEventListener(e, updateCursor));

  // Tab = 4 espaces ; Échap puis Tab permet de sortir de l'éditeur
  let escaped = false;
  area.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { escaped = true; return; }
    if (e.key === "Tab" && !e.shiftKey && !escaped) {
      e.preventDefault();
      area.setRangeText("    ", area.selectionStart, area.selectionEnd, "end");
      render();
    }
    escaped = false;
  });

  render();
});

/* ========== Glisser-déposer des fichiers ========== */
window.addEventListener("DOMContentLoaded", () => {
  // Empêche le navigateur d'ouvrir un fichier lâché à côté de la zone
  ["dragover", "drop"].forEach((type) => {
    window.addEventListener(type, (e) => {
      if (!e.target.matches('input[type="file"]')) e.preventDefault();
    });
  });

  document.querySelectorAll(".dropzone").forEach((zone) => {
    const input = zone.querySelector("input");
    const title = zone.querySelector(".dropzone-title");
    const hint = zone.querySelector(".dropzone-hint");

    ["dragenter", "dragover"].forEach((t) => input.addEventListener(t, () => zone.classList.add("dragging")));
    ["dragleave", "drop"].forEach((t) => input.addEventListener(t, () => zone.classList.remove("dragging")));

    input.addEventListener("change", () => {
      const file = input.files[0];
      const valid = !!file && file.name.toLowerCase().endsWith(input.accept);
      zone.classList.toggle("ready", valid);
      zone.classList.toggle("invalid", !!file && !valid);
      if (valid) {
        title.textContent = file.name;
        hint.textContent = `${(file.size / 1024).toFixed(1)} Ko · cliquez pour changer`;
      } else {
        input.value = "";
        title.textContent = file ? `Format refusé : choisissez un fichier ${input.accept}` : title.dataset.default;
        hint.textContent = hint.dataset.default;
      }
    });
  });
});

/* ========== Effets visuels ========== */
window.addEventListener("DOMContentLoaded", () => {
  const hero = document.querySelector(".hero");
  const bar = document.querySelector(".scroll-progress");

  // Lumière qui suit la souris dans la bannière
  hero?.addEventListener("pointermove", (e) => {
    const box = hero.getBoundingClientRect();
    hero.style.setProperty("--mx", `${e.clientX - box.left}px`);
    hero.style.setProperty("--my", `${e.clientY - box.top}px`);
  });

  // Barre de progression du scroll sous la navigation
  function updateProgress() {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const nav = document.querySelector(".sidebar");
    if (!bar || !nav) return;
    bar.style.top = `${nav.offsetHeight}px`;
    bar.style.transform = `scaleX(${max > 0 ? window.scrollY / max : 0})`;
  }
  window.addEventListener("scroll", updateProgress, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();

});

/* ========== Apparition du rapport ========== */
window.addEventListener("DOMContentLoaded", () => {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.querySelectorAll("#snippet-result, #file-result").forEach((box) => {
    new MutationObserver(() => {
      const report = box.querySelector(".report");
      if (!report) return;
      report.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
      if (reduced) return;

      // Le pourcentage monte de 0 jusqu'au résultat
      const label = report.querySelector("[data-count]");
      const target = Number(label.dataset.count);
      let start;
      label.textContent = "0.0%";
      function tick(time) {
        start ??= time;
        const t = Math.min(1, (time - start) / 1200);
        label.textContent = `${(target * (1 - Math.pow(1 - t, 3))).toFixed(1)}%`;
        if (t < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }).observe(box, { childList: true });
  });
});

/* ========== Mode clair / sombre ========== */
window.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const toggle = document.getElementById("theme-toggle");
  if (!toggle) return;
  const isDark = () => root.dataset.theme === "dark";
  toggle.setAttribute("aria-pressed", String(isDark()));

  toggle.addEventListener("click", () => {
    const next = isDark() ? "light" : "dark";
    root.classList.add("theme-switching");
    root.dataset.theme = next;
    toggle.setAttribute("aria-pressed", String(next === "dark"));
    try { localStorage.setItem("theme", next); } catch (e) {}
    setTimeout(() => root.classList.remove("theme-switching"), 400);
  });
});