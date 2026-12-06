"""Two docs pages, English and French: use cases (which markets, what is and is not shown) and trust and verification
(verify, screen, attest). Text only; every claim is backed by a test or a cited public source."""
from scaffold import REPO, doc

ISSUES = REPO + "/issues"

PRESETS = [  # (name, English, French)
    ("rtb", "real-time ad-bid scoring", "scoring d'enchères publicitaires en temps réel"),
    ("credit", "credit and loan applications", "demandes de crédit et de prêt"),
    ("claims", "insurance claims", "sinistres d'assurance"),
    ("alerts", "security (SIEM) alerts", "alertes de sécurité (SIEM)"),
    ("moderation", "content moderation", "modération de contenu"),
    ("telecom", "telecom billing and fraud", "facturation et fraude télécom"),
    ("health", "healthcare claims and triage", "demandes et triage en santé"),
    ("supplychain", "supply-chain demand and logistics risk", "demande et risque logistique"),
    ("maintenance", "predictive-maintenance sensor anomalies", "anomalies de capteurs (maintenance prédictive)"),
    ("recommendation", "e-commerce recommendation relevance", "pertinence de recommandation e-commerce"),
    ("recruiting", "candidate screening", "tri de candidatures"),
    ("grid", "energy-grid load and anomalies", "charge et anomalies du réseau électrique"),
]

EN = dict(
    uc_title="Use cases", uc_lead="Where the same placement mechanism applies, and what is and is not shown.",
    uc_body=f'''<div class="callout warn"><b>Early software</b>Measured on one machine (a 2017 MacBook Pro) and in CI. Nothing here has been run on a data-center GPU or a second machine; see <a href="limits.html">Limitations</a>.</div>
<h2>GPU fleets and rented GPUs</h2>
<p>The clearest problem we found in public sources is trust in the hardware: Meta reports silent data corruption at about one fault per thousand devices, ByteDance studied 23 defective production GPUs, and Databricks built its own GPU health monitor. What the project offers: <a href="trust.html">redundant execution, fleet screening and signed attestations</a>; the planner, which prices each device and runs the cheapest correct one; and <code>spatial market</code>, live GPU prices from a public marketplace (read-only, no account, nothing rented).</p>
<h2>Software workloads</h2>
<p>These twelve presets are <b>names over one kernel</b> (<code>batch_score</code>, a batch logistic score). The signals and weights are synthetic: there is no trained model and no customer data, so they show where and at what cost a scoring job runs, never how good a model is. A test checks each preset returns exactly the same result as the generic kernel.</p>
<table><thead><tr><th>Preset</th><th>Scores</th><th>Try it</th></tr></thead><tbody>
{{rows}}</tbody></table>
<h2>Other</h2>
<p><code>spatial automotive</code> places a task graph on a catalogue of in-vehicle chips <b>you declare</b> (throughput, power, NPU support). No automotive chip was measured and no safety certification is implied.</p>
<h2>Work with us</h2>
<p>If you run one of these workloads and want it measured, <a href="{ISSUES}" rel="noopener">open an issue on GitHub</a> describing it (no data needed). We measure where and at what cost your scoring runs, share the result with you, and publish it only with your agreement. The console runs on your own machine; there is no hosted service yet.</p>''',
    uc_rail=[("Try a preset", '<span class="k">$ spatial optimize compute \\\n    --family pk_credit \\\n    --params \'{"n":256,"signals":16}\' \\\n    --execute</span>'),
             ("Live GPU price", '<span class="k">$ spatial market --gpu H100</span>\n<span class="d">read-only, no account,\nno money spent</span>')],
    tr_title="Trust and verification", tr_lead="Run the same job twice, compare, and say what that does and does not prove.",
    tr_body='''<div class="callout warn"><b>What a pass means</b>Agreement between executors is evidence, not proof. Every fault in the tests is injected; no real hardware fault has been observed here, and nothing has run on NVIDIA or AMD hardware.</div>
<h2>Redundant execution: <code>spatial verify</code></h2>
<p>Run the same kernel on two or more devices and compare the results, bit for bit for integer kernels or within a stated tolerance for floats. It is not cryptographic proof and does not stop two providers from returning the same wrong answer.</p>
<h2>Fleet screening: <code>spatial screen</code></h2>
<p>Every executor runs the same job; the majority wins; the odd one out is named. With three executors or more it can say <i>which</i> is wrong (with two that disagree nobody can tell). A crashing executor is reported, not raised. <code>--repeats</code> runs each executor several times to catch a device that contradicts itself, and a slow executor is flagged only against peers of the same kind.</p>
<p><b>Known-answer kernels are a first filter, not a clean bill of health.</b> ByteDance's OSDI 2026 study of 23 defective production GPUs found that synthetic micro-benchmarks, the usual practice, miss over 60 % of defective devices because the corruption depends on the data and on the unit. Feed <code>screen</code> your real workload and its real inputs.</p>
<h2>Signed attestations: <code>spatial attest</code></h2>
<p>A screening result is signed (Ed25519) and appended to a history in which each report carries the hash of the previous one, so editing or removing an old report breaks the chain. A signature proves integrity, <b>not identity</b>: the public key travels with the report, so a verifier must pin the key it expects. Reports state what was run and their own limits, and leave out host name and user.</p>
<h2>Sources</h2>
<p><a href="https://engineering.fb.com/2025/07/22/data-infrastructure/how-meta-keeps-its-ai-hardware-reliable/" rel="noopener">Meta engineering</a> · <a href="https://www.usenix.org/system/files/osdi26-zheng.pdf" rel="noopener">ByteDance and SJTU, OSDI 2026</a> · <a href="https://www.databricks.com/blog/how-we-keep-gpus-reliable-across-databricks-ai" rel="noopener">Databricks</a></p>''',
    tr_rail=[("Screen a fleet", '<span class="k">$ spatial screen --repeats 3</span>\n<span class="d">HEALTHY: all 3 executors agree</span>'),
             ("A named fault", '<span class="k">$ spatial screen --simulate-fault 2</span>\n<span class="d">metal  outlier\nUNHEALTHY: outlier(s) against\na 2-of-3 majority: metal</span>')],
    th=("Preset", "Scores", "Try it"),
)

FR = dict(
    uc_title="Cas d'usage", uc_lead="Où le même mécanisme de placement s'applique, et ce qui est montré ou non.",
    uc_body=f'''<div class="callout warn"><b>Logiciel jeune</b>Mesuré sur une seule machine (un MacBook Pro 2017) et en CI. Rien n'a tourné sur un GPU de centre de données ni sur une seconde machine ; voir <a href="limits.html">Limitations</a>.</div>
<h2>Flottes de GPU et GPU loués</h2>
<p>Le problème le plus net trouvé dans les sources publiques est la confiance dans le matériel : Meta rapporte une corruption silencieuse d'environ une panne pour mille appareils, ByteDance a étudié 23 GPU défectueux en production, et Databricks a construit son propre moniteur de santé GPU. Ce que propose le projet : <a href="trust.html">exécution redondante, dépistage de flotte et attestations signées</a> ; le planificateur, qui chiffre chaque appareil et exécute le moins cher qui reste correct ; et <code>spatial market</code>, prix GPU en direct depuis une place de marché publique (lecture seule, aucun compte, rien de loué).</p>
<h2>Charges logicielles</h2>
<p>Ces douze préréglages sont des <b>noms posés sur un seul noyau</b> (<code>batch_score</code>, un score logistique par lot). Les signaux et poids sont synthétiques : pas de modèle entraîné, pas de données client. Ils montrent où et à quel coût un travail de scoring s'exécute, jamais la qualité d'un modèle. Un test vérifie que chaque préréglage rend exactement le même résultat que le noyau générique.</p>
<table><thead><tr><th>Préréglage</th><th>Score</th><th>À essayer</th></tr></thead><tbody>
{{rows}}</tbody></table>
<h2>Autre</h2>
<p><code>spatial automotive</code> place un graphe de tâches sur un catalogue de puces embarquées <b>que vous déclarez</b> (débit, puissance, prise en charge NPU). Aucune puce automobile n'a été mesurée et aucune certification de sécurité n'est sous-entendue.</p>
<h2>Travailler avec nous</h2>
<p>Si vous exploitez l'une de ces charges et voulez la faire mesurer, <a href="{ISSUES}" rel="noopener">ouvrez une issue sur GitHub</a> pour la décrire (aucune donnée nécessaire). Nous mesurons où et à quel coût votre scoring s'exécute, vous communiquons le résultat et ne le publions qu'avec votre accord. La console tourne sur votre propre machine ; il n'y a pas encore de service hébergé.</p>''',
    uc_rail=[("Essayer un préréglage", '<span class="k">$ spatial optimize compute \\\n    --family pk_credit \\\n    --params \'{"n":256,"signals":16}\' \\\n    --execute</span>'),
             ("Prix GPU en direct", '<span class="k">$ spatial market --gpu H100</span>\n<span class="d">lecture seule, aucun compte,\naucune dépense</span>')],
    tr_title="Confiance et vérification", tr_lead="Exécuter deux fois le même travail, comparer, et dire ce que cela prouve ou non.",
    tr_body='''<div class="callout warn"><b>Ce que veut dire un succès</b>L'accord entre exécuteurs est un indice, pas une preuve. Toutes les fautes des tests sont injectées ; aucune panne matérielle réelle n'a été observée ici et rien n'a tourné sur du matériel NVIDIA ou AMD.</div>
<h2>Exécution redondante : <code>spatial verify</code></h2>
<p>Lancer le même noyau sur deux appareils ou plus et comparer les résultats, au bit près pour les noyaux entiers ou dans une tolérance annoncée pour les flottants. Ce n'est pas une preuve cryptographique et cela n'empêche pas deux fournisseurs de rendre la même mauvaise réponse.</p>
<h2>Dépistage de flotte : <code>spatial screen</code></h2>
<p>Chaque exécuteur lance le même travail ; la majorité l'emporte ; l'exécuteur isolé est nommé. Avec trois exécuteurs ou plus, on peut dire <i>lequel</i> se trompe (avec deux qui divergent, personne ne peut le dire). Un exécuteur qui plante est signalé, pas propagé. <code>--repeats</code> lance chaque exécuteur plusieurs fois pour repérer un appareil qui se contredit, et un exécuteur lent n'est signalé que face à des pairs du même type.</p>
<p><b>Un noyau à réponse connue est un premier filtre, pas un certificat de bonne santé.</b> L'étude OSDI 2026 de ByteDance sur 23 GPU défectueux en production a trouvé que les micro-tests synthétiques, pratique courante, ratent plus de 60 % des appareils défectueux, parce que la corruption dépend des données et de l'unité. Donnez à <code>screen</code> votre vraie charge et ses vraies entrées.</p>
<h2>Attestations signées : <code>spatial attest</code></h2>
<p>Un résultat de dépistage est signé (Ed25519) et ajouté à un historique où chaque rapport porte le hachage du précédent : modifier ou retirer un ancien rapport casse la chaîne. Une signature prouve l'intégrité, <b>pas l'identité</b> : la clé publique voyage avec le rapport, donc le vérificateur doit épingler la clé qu'il attend. Les rapports disent ce qui a été exécuté et leurs propres limites, et omettent nom d'hôte et utilisateur.</p>
<h2>Sources</h2>
<p><a href="https://engineering.fb.com/2025/07/22/data-infrastructure/how-meta-keeps-its-ai-hardware-reliable/" rel="noopener">Ingénierie Meta</a> · <a href="https://www.usenix.org/system/files/osdi26-zheng.pdf" rel="noopener">ByteDance et SJTU, OSDI 2026</a> · <a href="https://www.databricks.com/blog/how-we-keep-gpus-reliable-across-databricks-ai" rel="noopener">Databricks</a></p>''',
    tr_rail=[("Dépister une flotte", '<span class="k">$ spatial screen --repeats 3</span>\n<span class="d">HEALTHY: all 3 executors agree</span>'),
             ("Une faute nommée", '<span class="k">$ spatial screen --simulate-fault 2</span>\n<span class="d">metal  outlier\nUNHEALTHY: outlier(s) against\na 2-of-3 majority: metal</span>')],
    th=("Préréglage", "Score", "À essayer"),
)


def render(lang: str) -> None:
    t = EN if lang == "en" else FR
    i = 1 if lang == "en" else 2
    rows = "".join(f'<tr><td><code>pk_{p[0]}</code></td><td>{p[i]}</td>'
                   f'<td><code>spatial optimize compute --family pk_{p[0]}</code></td></tr>\n' for p in PRESETS)
    doc("usecases", t["uc_title"], t["uc_lead"], t["uc_body"].replace("{rows}", rows), t["uc_rail"])
    doc("trust", t["tr_title"], t["tr_lead"], t["tr_body"], t["tr_rail"])
