const SNIPPET_PRESETS = {
  high_complexity: {
    filename: "traitement_complexe.py",
    code: `def analyser_graphe(noeuds, seuils, flags):
    score = 0
    for n in noeuds:
        for s in seuils:
            if n > s and flags.get("actif"):
                if n % 2 == 0:
                    score += (n - s) * 2
                else:
                    score += (n - s)
            elif n == s:
                score += 1
            else:
                if s < 0 and not flags.get("ignorer_negatifs"):
                    score -= 2
                elif s == 0:
                    score += 0
    while score > 1000:
        if score % 3 == 0:
            score //= 3
        else:
            score //= 2
    return score
`
  },
  clean_simple: {
    filename: "module_propre.py",
    code: `def additionner(a: int, b: int) -> int:
    """Additionne deux entiers."""
    return a + b


def saluer(nom: str) -> str:
    """Retourne un message de bienvenue."""
    return f"Bonjour, {nom}!"
`
  },
  medium_logic: {
    filename: "module_exemple.py",
    code: `def calculer_remise(prix, client_type, quantite, promo):
    total = 0
    for i in range(quantite):
        if client_type == "VIP":
            if promo and prix > 100:
                total += prix * 0.7
            else:
                total += prix * 0.85
        elif client_type == "REGULIER":
            if quantite > 10:
                total += prix * 0.9
            else:
                total += prix
        else:
            total += prix
    return total
`
  },
  data_validator: {
    filename: "validateur_donnees.py",
    code: `def valider_enregistrements(lignes):
    valides = []
    erreurs = 0
    for idx, ligne in enumerate(lignes):
        if not ligne or "id" not in ligne:
            erreurs += 1
            continue
        if ligne.get("age", 0) < 0 or ligne.get("age", 0) > 130:
            erreurs += 1
        elif ligne.get("score") is not None and ligne["score"] >= 50:
            valides.append(ligne["id"])
        else:
            erreurs += 1
    return {"valides": valides, "erreurs": erreurs}
`
  }
};

function riskClass(niveau) {
  if (niveau === "Élevé") return "risk-high";
  if (niveau === "Moyen") return "risk-medium";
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
  const m = data.metriques || {};

  return `
    <div class="alert ${riskClass(data.niveau_risque)}">
      <strong>Fichier :</strong> ${escapeHtml(nomAffiche)} —
      <strong>Probabilité de bug :</strong> ${pct}% —
      <strong>Niveau de risque :</strong> ${escapeHtml(data.niveau_risque || "N/A")}
    </div>
    <div class="bug-diagnostic">
      <p><strong>Type de bug :</strong> ${bugType}</p>
      <p><strong>Détail :</strong> ${bugDetail}</p>
    </div>
    <table>
      <thead>
        <tr>
          <th>LOC</th>
          <th>SLOC</th>
          <th>Ratio Comm.</th>
          <th>Fonctions</th>
          <th>Conditions</th>
          <th>Boucles</th>
          <th>Complexité Cyclo.</th>
          <th>Commits</th>
          <th>Bugfix Commits</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>${m.loc ?? "-"}</td>
          <td>${m.sloc ?? "-"}</td>
          <td>${m.comment_ratio !== undefined ? Number(m.comment_ratio).toFixed(2) : "-"}</td>
          <td>${m.num_functions ?? "-"}</td>
          <td>${m.num_conditions ?? "-"}</td>
          <td>${m.num_loops ?? "-"}</td>
          <td>${m.cyclomatic_complexity ?? "-"}</td>
          <td>${m.commit_count ?? "-"}</td>
          <td>${m.bugfix_commit_count ?? "-"}</td>
        </tr>
      </tbody>
    </table>
  `;
}

function renderMetricsReport(report) {
  const badge = document.getElementById("active-model-badge");
  if (badge && report && report.algorithme_actif) {
    badge.textContent = `Modèle actif : ${report.algorithme_actif}`;
  }
  const comp = (report && report.comparaison_modeles) || {};
  const entries = Object.values(comp);
  if (!entries.length) {
    return `<p>Modèle actif : <strong>${(report && report.algorithme_actif) || "N/A"}</strong>. Aucun rapport comparatif enregistré.</p>`;
  }
  const rows = entries
    .map(
      (r) => `
      <tr>
        <td><strong>${r.algorithme}</strong></td>
        <td>${(Number(r.accuracy) * 100).toFixed(2)}%</td>
        <td>${(Number(r.precision) * 100).toFixed(2)}%</td>
        <td>${(Number(r.recall) * 100).toFixed(2)}%</td>
        <td>${(Number(r.f1_score) * 100).toFixed(2)}%</td>
        <td>${r.roc_auc !== undefined ? Number(r.roc_auc).toFixed(4) : "-"}</td>
      </tr>`
    )
    .join("");

  return `
    <table>
      <thead>
        <tr>
          <th>Algorithme</th>
          <th>Accuracy</th>
          <th>Precision</th>
          <th>Recall</th>
          <th>F1-Score</th>
          <th>ROC-AUC</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

async function loadMetrics() {
  const box = document.getElementById("metrics-summary");
  if (!box) return;
  try {
    const res = await fetch("/metrics");
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
    box.innerHTML = renderMetricsReport(data);
  } catch (err) {
    box.innerHTML = `<p class="error">Erreur de chargement des métriques : ${err.message}</p>`;
  }
}

window.addEventListener("DOMContentLoaded", () => {
  // Navigation entre les 4 onglets
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const target = document.getElementById(btn.dataset.tab);
      if (target) target.classList.add("active");
    });
  });

  // Synchronisation du menu déroulant de scénarios
  const presetSelect = document.getElementById("preset-select");
  const codeTextarea = document.getElementById("snippet-code");

  function syncPreset() {
    if (!presetSelect || !codeTextarea) return;
    const preset = SNIPPET_PRESETS[presetSelect.value] || SNIPPET_PRESETS.high_complexity;
    codeTextarea.value = preset.code;
  }

  if (presetSelect) {
    presetSelect.addEventListener("change", syncPreset);
  }
  syncPreset();

  // Onglet 1 : Analyse d'un scénario / snippet
  document.getElementById("btn-analyze-snippet")?.addEventListener("click", async () => {
    const box = document.getElementById("snippet-result");
    const key = (presetSelect && presetSelect.value) || "high_complexity";
    const preset = SNIPPET_PRESETS[key] || SNIPPET_PRESETS.high_complexity;
    const contenu = codeTextarea ? codeTextarea.value : preset.code;

    if (box) {
      box.classList.remove("hidden");
      box.innerHTML = "Analyse en cours...";
    }
    try {
      const res = await fetch("/predict/snippet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nom_fichier: preset.filename,
          contenu: contenu
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      if (box) box.innerHTML = renderSinglePrediction(data, preset.filename);
    } catch (err) {
      if (box) box.innerHTML = `<div class="alert risk-high">Erreur : ${err.message}</div>`;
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
      box.innerHTML = "Analyse du fichier...";
    }
    const form = new FormData();
    form.append("file", selectedFile);
    try {
      const res = await fetch("/predict/file", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      if (box) box.innerHTML = renderSinglePrediction(data, selectedFile.name);
    } catch (err) {
      if (box) box.innerHTML = `<div class="alert risk-high">Erreur : ${err.message}</div>`;
    }
  });

  // Onglet 3 : Analyse d'un dépôt Git local
  document.getElementById("btn-analyze-git")?.addEventListener("click", async () => {
    const pathInput = document.getElementById("git-path-input");
    const box = document.getElementById("git-result");
    if (!pathInput || !box) return;

    box.classList.remove("hidden");
    box.innerHTML = "Analyse du dépôt Git en cours...";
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
        <p><strong>Total fichiers analysés :</strong> ${data.total_analyses} — <strong>À risque élevé :</strong> ${data.fichiers_a_risque}</p>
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
      box.innerHTML = `<div class="alert risk-high">Erreur : ${err.message}</div>`;
    }
  });

  // Onglet 4 : Métriques & ré-entraînement CSV
  document.getElementById("btn-refresh-metrics")?.addEventListener("click", loadMetrics);

  document.getElementById("btn-train-csv")?.addEventListener("click", async () => {
    const input = document.getElementById("csv-file-input");
    const box = document.getElementById("train-result");
    if (!input || !input.files.length || !box) return;

    box.classList.remove("hidden");
    box.innerHTML = "Entraînement des modèles en cours...";
    const form = new FormData();
    form.append("file", input.files[0]);
    try {
      const res = await fetch("/train/dataset", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Erreur HTTP ${res.status}`);
      box.innerHTML = `<p><strong>Entraînement terminé.</strong></p>` + renderMetricsReport(data);
      await loadMetrics();
    } catch (err) {
      box.innerHTML = `<div class="alert risk-high">Erreur : ${err.message}</div>`;
    }
  });

  loadMetrics();
});