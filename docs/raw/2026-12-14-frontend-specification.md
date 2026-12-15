# GroundControl — Specifica del Frontend (NiceGUI)

> Specifica funzionale e architetturale delle pagine della dashboard NiceGUI e del sistema generalizzato di notifiche e approvazioni *human-in-the-loop* per GroundControl.

| Metadato | Valore |
|---|---|
| Stato | Bozza di progettazione |
| Versione del documento | 0.1.0 |
| Progetto | `GroundControl` |
| Tecnologia UI | NiceGUI (extra opzionale `groundcontrol[ui]`) |
| Riferimento principale | [spec-engine-specifica-tecnica.md](../spec-engine-specifica-tecnica.md) |
| Aggiornamento chiave | Introduzione del flusso di approvazione tramite notifica frontend con diff comparativo Prima/Dopo, generalizzato a più casistiche |

## Convenzioni

- **[R] Requisito:** comportamento espressamente richiesto o necessario per soddisfare un requisito.
- **[P] Proposta:** soluzione architetturale o UX consigliata, raffinabile in implementazione.
- **[D] Decisione aperta:** scelta da consolidare prima o durante l'implementazione.
- **[N] Non obiettivo:** funzionalità esplicitamente fuori dal perimetro iniziale.

---

## Indice

1. [Scopo, principi e aggiornamento architetturale](#1-scopo-principi-e-aggiornamento-architetturale)
2. [Architettura UI: layout globale, navigazione e mappa delle pagine](#2-architettura-ui-layout-globale-navigazione-e-mappa-delle-pagine)
3. [Sistema generalizzato di Notifiche e Approvazioni (HITL)](#3-sistema-generalizzato-di-notifiche-e-approvazioni-hitl)
4. [Specifica dettagliata delle pagine](#4-specifica-dettagliata-delle-pagine)
   - 4.1 [Overview (`/`)](#41-overview-)
   - 4.2 [Approvazioni e Notifiche (`/approvals`, `/approvals/{id}`)](#42-approvazioni-e-notifiche-approvals-approvalsid)
   - 4.3 [Specifications Explorer (`/specs`, `/specs/{id}`)](#43-specifications-explorer-specs-specsid)
   - 4.4 [Knowledge Graph Explorer (`/graph`)](#44-knowledge-graph-explorer-graph)
   - 4.5 [Lean & Formal Explorer (`/lean`, `/lean/{id}`)](#45-lean--formal-explorer-lean-leanid)
   - 4.6 [Code Bindings & Coverage (`/bindings`, `/bindings/{id}`)](#46-code-bindings--coverage-bindings-bindingsid)
   - 4.7 [Workflows & Tasks (`/workflows`, `/tasks/{id}`)](#47-workflows--tasks-workflows-tasksid)
   - 4.8 [Instructions & Governance (`/instructions`)](#48-instructions--governance-instructions)
   - 4.9 [Verification & Runs (`/verification`, `/runs/{id}`)](#49-verification--runs-verification-runsid)
   - 4.10 [Ricerca Unificata (`/search`)](#410-ricerca-unificata-search)
   - 4.11 [Documentazione & Report (`/docs`)](#411-documentazione--report-docs)
5. [Reattività, concorrenza e contratti con il Service Layer](#5-reattivita-concorrenza-e-contratti-con-il-service-layer)
6. [Sicurezza, fedeltà dei dati e requisiti non funzionali](#6-sicurezza-fedelta-dei-dati-e-requisiti-non-funzionali)
7. [Roadmap frontend e criteri di accettazione](#7-roadmap-frontend-e-criteri-di-accettazione)

---

<a id="1-scopo-principi-e-aggiornamento-architetturale"></a>
## 1. Scopo, principi e aggiornamento architetturale

### 1.1 Ruolo del frontend

Il frontend NiceGUI è la finestra principale con cui l'utente umano osserva, esplora, ricerca, supervisiona e **autorizza** il lavoro svolto dagli agenti AI su un progetto GroundControl.

- **[R] Base dati condivisa:** il frontend legge e agisce esclusivamente tramite il *Service Layer* Python condiviso con la CLI. Nessuna logica di dominio, validazione o risoluzione di policy risiede solo nella UI.
- **[R] Dipendenza opzionale:** NiceGUI è installabile via `groundcontrol[ui]`. La CLI continua a funzionare senza NiceGUI installato.
- **[R] Stato fedele e non ingannevole:** ogni vista distingue esplicitamente *snapshot corrente*, *ultima run* e *ultima revisione verificata*. Le metriche per categoria (copertura, binding, prove Lean, conformità, test) non vengono mai collassate in un'unica «percentuale di correttezza».
- **[R] Local-first:** il server si avvia per default su `127.0.0.1` (`spec dashboard`), senza servizi cloud né autenticazione multiutente nell'MVP.

### 1.2 Aggiornamento architetturale: Approvazioni tramite notifica frontend

> **Nota di allineamento con la specifica tecnica principale:** nella bozza iniziale (`spec-engine-specifica-tecnica.md`, sezioni 13 e 19.10), la governance era descritta come puramente *advisory* e la dashboard come strumento di sola osservazione privo di meccanismi di approvazione. **Questo aggiornamento estende il modello** introducendo un flusso strutturato di approvazione *human-in-the-loop* (HITL) gestito dal frontend tramite notifiche.

- **[R] Approvazione via notifica per specifiche protette:** quando un agente tenta di modificare una specifica che richiede autorizzazione (`approval_required`), la modifica **non viene applicata immediatamente**: il sistema registra una proposta pendente contenente il comando/operazione che darà il via alla modifica e invia una **notifica al frontend** che mostra le modifiche proposte comparate allo stato attuale (diff Prima/Dopo). La modifica viene eseguita solo dopo l'approvazione esplicita dell'utente dal frontend.
- **[R] Meccanismo generalizzato:** lo stesso pattern (proposta pendente → notifica nel frontend → confronto Prima/Dopo e contesto → decisione dell'utente → esecuzione o rifiuto restituito all'agente) è progettato come infrastruttura trasversale riutilizzabile per più casistiche (artefatti formali protetti, istruzioni/workflow, gate umani di workflow, azioni ad alto impatto, richieste di decisione dell'agente).
- **[P] Modalità configurabile:** il progetto può configurare quali categorie attivano il gate di approvazione frontend (`approval_gated`) e quali emettono solo un avviso (`advisory`), mantenendo `approval_gated` come default per le specifiche `approval_required`.

---

<a id="2-architettura-ui-layout-globale-navigazione-e-mappa-delle-pagine"></a>
## 2. Architettura UI: layout globale, navigazione e mappa delle pagine

### 2.1 Layout globale (App Shell)

Tutte le pagine condividono una shell persistente composta da:

1. **Top Header Bar:**
   - Identità progetto: nome progetto (`GroundControl | <project_name>`) e percorso root.
   - Indicatore **Snapshot corrente** (hash breve + badge `dirty/stale` se ci sono modifiche non ancora verificate).
   - Pill di stato **Ultima verifica** (`PASS`, `FAIL`, `STALE`, `NEVER RUN`) cliccabile verso `/verification`.
   - **Quick Search (`Ctrl+K`)**: barra/modale di ricerca rapida verso `/search`.
   - **Centro Notifiche (campanella con badge numerico):** mostra il conteggio delle richieste di approvazione in attesa (`pending`) e apre un drawer rapido con link diretto a `/approvals/{id}`.
   - Indicatore stato **Sync / Watcher** (`Live`, `Aggiornamento...`, `Disconnesso`) e badge `READ-ONLY` se avviato con `--read-only`.
2. **Left Navigation Sidebar (raggruppata per area):**
   - *Supervisione*: Overview, Approvazioni & Notifiche (con badge live dei pending).
   - *Conoscenza*: Specifications, Knowledge Graph, Lean & Formal, Code Bindings.
   - *Processo*: Workflows & Tasks, Instructions & Governance.
   - *Verifica & Output*: Verification & Runs, Search, Documentation & Reports.
3. **Global Notification Toasts:**
   - All'arrivo di una nuova richiesta di approvazione, compare un toast persistente/evidenziato in alto a destra con: categoria, entità coinvolte, breve motivazione e pulsante diretto **«Ispeziona diff»** (che naviga a `/approvals/{id}`).
   - Notifiche informative non bloccanti (fine `spec run`, nuova invalidazione, conflitto rilevato) compaiono come toast chiudibili automaticamente e restano consultabili nello storico notifiche.

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ GroundControl | wallet | Snap: a31c (STALE) | Last run: FAIL | [Ctrl+K] | 🔔2 │
├────────────────────┬──────────────────────────────────────────────────────────┤
│ SUPERVISIONE       │                                                          │
│  Overview          │  [Contenuto della pagina attiva]                         │
│  Approvazioni (2)  │                                                          │
│                    │                                                          │
│ CONOSCENZA         │                                                          │
│  Specifications    │                                                          │
│  Knowledge Graph   │                                                          │
│  Lean & Formal     │                                                          │
│  Code Bindings     │                                                          │
│                    │                                                          │
│ PROCESSO           │                                                          │
│  Workflows & Tasks │                                                          │
│  Instructions      │                                                          │
│                    │                                                          │
│ VERIFICA & OUTPUT  │                                                          │
│  Verification      │                                                          │
│  Search            │                                                          │
│  Docs & Reports    │                                                          │
└────────────────────┴──────────────────────────────────────────────────────────┘
```

### 2.2 Mappa completa delle pagine

| # | Pagina | Rotte | Scopo principale | Priorità |
|---|---|---|---|---|
| 1 | **Overview** | `/` | Stato sintetico del progetto, metriche separate, coda approvazioni pendenti, task attivi, ultima diagnostica | MVP (4A) |
| 2 | **Approvazioni & Notifiche** | `/approvals`, `/approvals/{id}` | Gestione notifiche e approvazione/rifiuto delle modifiche proposte dagli agenti con diff comparativo Prima/Dopo | MVP (4A) |
| 3 | **Specifications Explorer** | `/specs`, `/specs/{id}` | Esplorazione gerarchica e tabellare delle spec in formato umano, policy effettiva, revisioni e relazioni | MVP (4A) |
| 4 | **Knowledge Graph Explorer** | `/graph` | Visualizzazione interattiva del grafo entità/relazioni, filtraggio sottografi e *Impact Analysis* visuale | MVP (4A) |
| 5 | **Lean & Formal Explorer** | `/lean`, `/lean/{id}` | Moduli Lean, definizioni, enunciati e prove, controllo assiomi e stato di conformità modello↔codice | MVP (4A) |
| 6 | **Code Bindings & Coverage** | `/bindings`, `/bindings/{id}` | Collegamenti spec↔simboli, fingerprint, simboli mancanti/ambigui/scoperti, anteprima codice read-only | MVP (4A) |
| 7 | **Workflows & Tasks** | `/workflows`, `/tasks/{id}` | Diagrammi workflow, stato task attivi/storici, checkpoint, cronologia transizioni e gate umani | MVP (4A) |
| 8 | **Instructions & Governance** | `/instructions` | Istruzioni persistenti per scope/fase, conflitti, inventario entità protette, regole di trigger approvazioni | Fase 4B |
| 9 | **Verification & Runs** | `/verification`, `/runs/{id}` | Storico `spec run`, dettaglio diagnostica e controesempi, trend temporali, avvio manuale verifica | MVP (4A) |
| 10 | **Ricerca Unificata** | `/search` | Ricerca trasversale esatta, strutturata, FTS5 e semantica opzionale su tutte le entità | MVP (4A) |
| 11 | **Documentazione & Report** | `/docs` | Anteprima e esportazione on-demand di report umani (Markdown, HTML, Mermaid, DOT, SVG) dalla IR | Fase 4B |

---

<a id="3-sistema-generalizzato-di-notifiche-e-approvazioni-hitl"></a>
## 3. Sistema generalizzato di Notifiche e Approvazioni (HITL)

### 3.1 Flusso end-to-end

```mermaid
sequenceDiagram
    participant AG as Agente AI (CLI)
    participant SVC as Service Layer
    participant ST as Storage / Approval Store
    participant UI as Frontend NiceGUI
    participant HU as Utente Umano

    AG->>SVC: Comando di modifica (es. spec node update S042 ...)
    SVC->>SVC: Valida schema, risolve policy effettiva e calcola diff + impatto
    alt Operazione soggetta ad approvazione
        SVC->>ST: Salva ApprovalRequest (stato: pending, payload comando, diff, expected_revision)
        SVC-->>UI: Emette evento real-time (nuova notifica)
        SVC-->>AG: Risposta JSON {status: "pending_approval", approval_id: "APR-014", ...}
        UI->>HU: Toast + badge campanella + voce in /approvals
        HU->>UI: Apre /approvals/APR-014, esamina diff Prima/Dopo e impatto
        alt Utente clicca "Approva e applica"
            UI->>SVC: approve(APR-014, note)
            SVC->>SVC: Verifica expected_revision (anti-stale) ed esegue il comando atomicamente
            SVC->>ST: Aggiorna entità, invalida evidenze, marca APR-014 = approved + risultato
            SVC-->>UI: Conferma applicazione e aggiornamento viste
            AG->>SVC: Polling / --wait / resume riceve esito approved + risultato comando
        else Utente clicca "Rifiuta" o "Richiedi modifiche"
            UI->>SVC: reject(APR-014, reason) / request_changes(APR-014, feedback)
            SVC->>ST: Marca APR-014 = rejected / changes_requested + feedback
            AG->>SVC: Riceve stato e motivazione strutturata per riformulare
        end
    else Operazione autonoma (mutable)
        SVC->>ST: Applica immediatamente
        SVC-->>AG: Risposta JSON {ok: true, ...}
    end
```

### 3.2 Casistiche supportate (estendibilità del meccanismo)

Il sistema modella ogni richiesta attraverso una `category` tipizzata, così che la stessa UI di notifica e revisione gestisca sia le modifiche alle specifiche sia altri punti di controllo umani:

| Categoria (`category`) | Trigger tipico | Contenuto principale del diff / confronto | Effetto dell'approvazione |
|---|---|---|---|
| `spec_modification` | Update, delete, move o cambio policy di una spec con `approval_required` (diretta o ereditata) | Diff strutturato campo-per-campo (intent, behavior, errors, assumptions, policy) + archi aggiunti/rimossi | Esegue il comando `node.update` / `node.delete` / `apply` atomicamente |
| `formal_modification` | Modifica di enunciati di teoremi obbligatori, modelli Lean protetti o allowlist assiomi | Diff del codice Lean (enunciati/definizioni) + lista spec e prove impattate | Applica o conferma la modifica agli artefatti formali |
| `process_modification` | Modifica di istruzioni `required`/`approval_required` o definizioni di workflow protette | Diff del testo/scope istruzione o diff del grafo fasi/transizioni del workflow | Salva la nuova revisione dell'istruzione o del workflow |
| `workflow_human_gate` | Transizione di un task verso una fase che dichiara un gate di tipo `human_approval` (es. design sign-off, pre-merge) | Riepilogo del task, artefatti prodotti nella fase, esito ultimo `spec run` e transizione richiesta (`from → to`) | Sblocca e registra la transizione del task (`workflow.next`) |
| `high_impact_action` | Eliminazione con dipendenze, modifica configurazione test runner, risoluzione binding ambiguo, cambio perimetro copertura | Diff configurazione/binding + albero dell'impatto e delle evidenze invalidate | Esegue l'operazione ad alto impatto |
| `agent_decision_request` | Richiesta esplicita dell'agente in caso di ambiguità o conflitto tra istruzioni | Domanda strutturata + opzioni proposte dall'agente con pro/contro e impatti | Registra la scelta selezionata dall'utente e la restituisce all'agente |

### 3.3 Contratto dati di una richiesta di approvazione (`ApprovalRequest`)

```json
{
  "id": "APR-014",
  "schema_version": 1,
  "category": "spec_modification",
  "status": "pending",
  "title": "Aggiorna contratto S042: negare accesso a utenti disattivati",
  "created_at": "2026-12-14T11:25:00Z",
  "expires_at": null,
  "source": {
    "actor": "agent",
    "task_id": "T012",
    "workflow_stage": "specification",
    "command": "node.update"
  },
  "trigger": {
    "policy": "approval_required",
    "policy_source": "S010",
    "reason": "Stable security contract"
  },
  "rationale": "Il nuovo requisito richiede che un admin disattivato non possa leggere risorse.",
  "action": {
    "operation": "node.update",
    "target_ids": ["S042"],
    "expected_revisions": {"S042": 4},
    "payload": {
      "behavior": [
        "Deny access to any inactive user regardless of role",
        "Allow active admin to read any resource",
        "Allow active owner to read own resource"
      ]
    }
  },
  "diff": {
    "format": "structured_fields",
    "entries": [
      {
        "entity_id": "S042",
        "entity_kind": "contract",
        "before": {"behavior": ["Allow admin to read any resource", "Allow active owner to read own resource"]},
        "after": {"behavior": ["Deny access to any inactive user regardless of role", "Allow active admin to read any resource", "Allow active owner to read own resource"]}
      }
    ]
  },
  "impact": {
    "direct": ["B042", "L042", "P042", "T042"],
    "transitive": ["S051"],
    "invalidated_evidence": ["E093"],
    "policy_relaxed": false
  },
  "resolution": null
}
```

### 3.4 Ciclo di vita degli stati e protezione contro modifiche obsolete

- **Stati della richiesta:** `pending` → `approved` (con `execution_result`), `rejected`, `changes_requested`, `cancelled` (annullata dall'agente), `stale` (la revisione dell'entità target è cambiata nel frattempo), `expired` (se configurato un TTL).
- **[R] Verifica di freschezza prima dell'esecuzione:** al clic su **Approva e applica**, il service layer controlla `expected_revisions` contro lo stato corrente. Se un'entità è cambiata nel frattempo, l'esecuzione viene bloccata con errore `REVISION_CONFLICT`, la richiesta passa a `stale` e la UI mostra il conflitto all'utente invece di sovrascrivere modifiche intermedie.
- **[P] Integrazione CLI:** i comandi che generano una proposta possono operare in modalità:
  - *Asincrona (default):* ritornano subito JSON con `status: "pending_approval"` e `approval_id`; l'agente può interrogare `spec approvals get APR-014` o attendere con `spec approvals wait APR-014`.
  - *Sincrona opzionale (`--wait --timeout <sec>`):* il comando CLI resta in attesa finché l'utente non approva o rifiuta dal frontend (o fino a timeout), restituendo direttamente il risultato finale dell'esecuzione.
- **[D] Dashboard non aperta:** se l'agente crea una richiesta mentre la dashboard NiceGUI non è attiva, la proposta viene comunque salvata nello storage autorevole (`.spec/approvals/`). Appena l'utente avvia `spec dashboard`, tutte le richieste `pending` appaiono immediatamente nel badge e nella pagina `/approvals`.

---

<a id="4-specifica-dettagliata-delle-pagine"></a>
## 4. Specifica dettagliata delle pagine

---

<a id="41-overview-"></a>
### 4.1 Overview (`/`)

**Scopo:** fornire all'utente una fotografia immediata e onesta dello stato del progetto, distinguendo stato attuale, ultima verifica e azioni umane richieste.

**Sezioni e componenti:**
1. **Banner Azioni Richieste (condizionale):** se esistono richieste in `pending`, mostra un banner prioritario in cima alla pagina con conteggio, anteprima delle prime 3 richieste e pulsante **«Vai alle approvazioni»**.
2. **KPI Cards separate (mai aggregate in una % unica):**
   - *Specifiche*: totale nodi, suddivisione per stato (`active`, `draft`, `deprecated`) e numero di spec protette (`approval_required`).
   - *Code Bindings*: `correnti / totali` + conteggio simboli mancanti/ambigui + copertura del perimetro obbligatorio (`coperti / obbligatori`).
   - *Lean & Formal*: stato build Lake, `teoremi richiesti verificati / totali`, esito policy assiomi.
   - *Test & Conformità*: ultimo esito suite applicativa (`passed / failed / skipped`) + stato conformità configurata.
   - Ogni card mostra chiaramente a quale snapshot si riferisce il numero (es. `Su snapshot a31c` vs `Obsoleto rispetto a b92f`).
3. **Pannello Task e Workflow Attivi:** elenco dei task `active` con workflow, fase corrente, ultimo checkpoint, eventuale gate umano in attesa e link diretto a `/tasks/{id}`.
4. **Trend delle Verifiche (ECharts):** grafico storico compatto delle ultime N run (esito pass/fail, durata, numero diagnostiche).
5. **Diagnostica Recente:** elenco filtrato degli ultimi errori (`E*`) e warning (`W*`) dell'ultima run, con codice stabile e link diretto all'entità interessata.

**Stati vuoti ed edge case:**
- Progetto appena inizializzato (0 spec, 0 run): mostra una guida chiara allo stato vuoto (nessun numero finto) con indicazioni sui comandi iniziali (`spec guide`, `spec run`).
- Ultima run positiva ma workspace modificato: evidenzia lo stato `STALE` in ambra, impedendo che la pagina appaia interamente verde.

---

<a id="42-approvazioni-e-notifiche-approvals-approvalsid"></a>
### 4.2 Approvazioni e Notifiche (`/approvals`, `/approvals/{id}`)

**Scopo:** centro operativo *human-in-the-loop* in cui l'utente riceve notifiche, confronta le modifiche proposte rispetto allo stato esistente, valuta l'impatto e decide se autorizzare l'esecuzione del comando.

**Layout (Master-Detail / Split View):**
- **Colonna sinistra — Coda richieste e filtri:**
  - Tab principali: `In attesa` (con contatore), `Storico decisioni` (`approved`, `rejected`, `changes_requested`, `stale`), `Altre notifiche` (eventi informativi del sistema).
  - Filtri: per `category`, per `task_id`, per `entity_id` o ricerca testuale.
  - Card compatta per ogni richiesta: badge categoria, titolo, target ID (es. `S042`), policy trigger, timestamp relativo e stato di freschezza (`Fresh` / `Stale`).
- **Colonna destra — Dettaglio e Revisione (`/approvals/{id}`):**
  1. **Intestazione decisione:** ID (`APR-014`), stato, categoria, origine (task/workflow/comando CLI), policy scatenante e nodo sorgente della policy (es. `approval_required ereditata da S010`).
  2. **Alert speciali:**
     - Banner rosso/ambra **«Rilassamento policy rilevato»** se la modifica riduce la protezione (es. da `approval_required` a `mutable`) o sposta il nodo sotto un genitore meno restrittivo.
     - Banner rosso **«Conflitto di revisione (Stale)»** se `expected_revision` non coincide più con la revisione attuale; disabilita il pulsante «Approva e applica».
  3. **Sezione Motivazione dell'Agente:** testo strutturato del *perché* viene chiesta la modifica, link al task corrente e allo stage del workflow.
  4. **Diff Viewer Comparativo (componente centrale):**
     - **Selettore modalità vista:** `Side-by-side (Prima | Dopo)`, `Unified`, `Raw JSON`.
     - **Diff semantico per campo:** mostra solo i campi modificati di default (con toggle «Mostra campi invariati»):
       - Campi testuali (`title`, `intent`, `reason`): diff a livello di riga/parola.
       - Liste (`behavior`, `inputs`, `errors`, `assumptions`, `out_of_scope`): elementi aggiunti (verde), rimossi (rosso), modificati (ambra).
       - Relazioni/archi (`edges`): archi aggiunti/rimossi con tipo e target.
       - Policy (`policy.declared`, `policy.effective` prima vs dopo).
       - Codice Lean o definizioni Workflow/Config: diff syntax-highlighted.
     - **Supporto operazioni batch (`spec apply`):** se la richiesta riguarda più entità in un'unica transazione atomica, mostra un elenco navigabile di tutte le entità coinvolte con il proprio diff individuale e un'unica decisione atomica sulla transazione.
     - **Per `agent_decision_request`:** invece del solo diff, mostra le opzioni strutturate proposte dall'agente come card selezionabili (radio) con descrizione e impatti.
  5. **Pannello Analisi d'Impatto:**
     - Elenco entità direttamente e transitivamente impattate (spec dipendenti, simboli/binding, modelli Lean, teoremi, test).
     - Elenco delle evidenze che verranno invalidate all'approvazione.
     - Link rapido «Apri impatto nel Knowledge Graph» (`/graph?impact=S042`).
  6. **Pannello Comando da Eseguire (collassabile):** mostra in modo trasparente il comando/operazione strutturata che il service layer eseguirà al clic su Approva (`operation`, `target_ids`, `expected_revisions`, `payload`).
  7. **Barra Azioni Umane (sticky in basso):**
     - Campo nota/motivazione (opzionale su Approva, consigliato/richiesto su Rifiuta e Richiedi modifiche).
     - Pulsante primario verde **«Approva e applica»** (con conferma leggera per azioni distruttive o policy relaxation).
     - Pulsante secondario ambra **«Richiedi modifiche»** (mantiene il feedback strutturato per l'agente senza applicare).
     - Pulsante rosso **«Rifiuta»** (chiude la proposta senza applicare).
     - In modalità `--read-only`: tutti i pulsanti decisionali sono disabilitati con tooltip esplicativo.

**Comportamento post-azione:**
- Dopo **Approva e applica**, la UI mostra immediatamente il risultato restituito dal service layer (nuova revisione creata, evidenze invalidate, eventuali warning) e aggiorna lo stato della richiesta ad `approved` con timestamp e log dell'esito.

---

<a id="43-specifications-explorer-specs-specsid"></a>
### 4.3 Specifications Explorer (`/specs`, `/specs/{id}`)

**Scopo:** consultare l'intera gerarchia delle specifiche in forma leggibile per gli esseri umani, navigando relazioni, policy ed evidenze di verifica.

**Layout e componenti:**
- **Pannello sinistro — Albero gerarchico (`parent_of`):** navigazione espandibile `Project → Domain → Module → Spec/Contract/Invariant`, con icone per `kind`, badge lucchetto per `approval_required` e pallino di stato verifica (`verified`, `stale`, `failed`, `unverified`).
- **Barra filtri:** filtro per `kind`, `status` (`active`, `draft`, `deprecated`), `effective_policy`, stato verifica, presenza di Lean, ricerca locale.
- **Vista Lista / Tabella (alternativa all'albero):** ordinabile per ID, revisione, scope, policy effettiva, stato verifica.
- **Vista Dettaglio Specifica (`/specs/{id}`):**
  - Header con ID stabile, `kind`, `revision`, `status`, breadcrumb gerarchico.
  - **Badge Proposta Pendente (condizionale):** se esiste un `ApprovalRequest` in attesa su questa spec, mostra un banner cliccabile «Modifica in attesa di approvazione (`APR-xxx`)».
  - **Card Governance:** policy dichiarata, policy effettiva, nodo sorgente dell'ereditarietà e motivazione.
  - **Contenuto umano renderizzato:** `intent`, `inputs`, `behavior`, `errors`, `assumptions`, `out_of_scope` (derivati dalla IR, mai modificati fuori dal service layer).
  - **Tab Relazioni & Tracciabilità:**
    - *Code Bindings* collegati (con link a `/bindings/{id}`).
    - *Formal Models & Theorems* collegati (con link a `/lean/{id}`).
    - *Tests & Conformance* collegati.
    - *Dipendenze e Dipendenti* (con pulsante «Analizza impatto»).
  - **Tab Storico Revisioni & Diff:** selezione di due revisioni per visualizzare il diff strutturato e le relative approvazioni passate.
  - **Tab Evidenze:** stato separato di struttura, binding, prove Lean, conformità e test applicativi per questa spec.

**Estensione post-MVP (Fase 4B/4C):** editing visuale di spec tramite form che invoca lo stesso service layer (rispettando validazione, `expected_revision` e logging).

---

<a id="44-knowledge-graph-explorer-graph"></a>
### 4.4 Knowledge Graph Explorer (`/graph`)

**Scopo:** esplorare visivamente architettura, dipendenze, vincoli e propagazione dell'impatto senza caricare grafi monolitici illeggibili.

**Componenti:**
- **Canvas interattivo (ECharts Graph):** pan, zoom, selezione nodi/archi, tooltip sintetico, colorazione configurabile (per `kind`, per `effective_policy` o per `verification_status`), stili di arco distinti per relazioni dichiarate vs inferite.
- **Controlli di esplorazione (toolbar superiore):**
  - Selettore radice / query iniziale (`--root`, `--scope`) e **profondità massima (`depth`)**.
  - Filtri per tipi di nodo (`spec`, `symbol`, `formal_model`, `theorem`, `test`, `instruction`) e tipi di arco (`parent_of`, `depends_on`, `implements`, `formalizes`, `constrains`, `verifies`).
  - Toggle **«Aggrega per modulo»** per repository grandi.
  - **Modalità Impact Analysis:** selezionato un nodo, evidenzia diretti, transitivi, entità protette coinvolte ed evidenze invalidate.
  - Indicatore esplicito quando il grafo visualizzato è filtrato o troncato per limiti di profondità/nodi.
- **Drawer laterale di ispezione:** al clic su un nodo o arco mostra i metadati essenziali, pulsante «Espandi vicini (+1 livello)» e deep-link alla pagina dedicata (`/specs/{id}`, `/lean/{id}`, `/bindings/{id}`).
- **Export rapido:** esportazione del sottografo corrente in Mermaid, DOT o SVG.

---

<a id="45-lean--formal-explorer-lean-leanid"></a>
### 4.5 Lean & Formal Explorer (`/lean`, `/lean/{id}`)

**Scopo:** ispezionare modelli formali, proprietà dimostrate, assunzioni, politica sugli assiomi e il confine preciso tra validità matematica del modello e conformità del codice applicativo.

**Componenti:**
- **Riepilogo Toolchain & Build:** versione `lean-toolchain`, stato ultima build Lake, durata, errori/warning del compilatore con file e riga.
- **Lista Modelli e Teoremi:** filtrabile per modulo, stato (`passed`, `failed`, `incomplete`, `not_required`), eseguibilità (`executable`), violazioni assiomi.
- **Vista Dettaglio (`/lean/{id}`):**
  - Metadati: modulo, percorso file `.lean`, definizione, `scope`, `assumptions` dichiarate, spec collegate.
  - **Codice definizione ed enunciati:** mostrati con syntax highlighting; il **corpo delle prove** è collassato di default ed espandibile su richiesta (coerente con la proiezione *definition_and_statements*).
  - **Verifica Assiomi:** lista esplicita degli assiomi da cui dipende ciascun teorema (inclusi transitivi), con evidenziazione rossa per `sorryAx` o assiomi fuori allowlist.
  - **Pannello Garanzie Separate (obbligatorio):** affianca in modo inequivocabile:
    1. *Build modello Lean*
    2. *Teoremi richiesti verificati dal kernel*
    3. *Conformità modello↔codice* (metodo, es. `differential` o `exhaustive`, numero casi, esaustività dominio)
    4. *Implementazione formalmente dimostrata* (`false` salvo prova di refinement).
  - Diagnostica Lean (errori/warning con posizione sorgente).

---

<a id="46-code-bindings--coverage-bindings-bindingsid"></a>
### 4.6 Code Bindings & Coverage (`/bindings`, `/bindings/{id}`)

**Scopo:** monitorare il legame tra specifiche foglia e simboli reali del codice, la freschezza dei fingerprint e la copertura del perimetro configurato.

**Componenti:**
- **Riepilogo Copertura:** barra/tabella per modulo/percorso configurato (`simboli coperti / simboli obbligatori`), con elenco esplicito dei simboli scoperti nel perimetro obbligatorio (senza penalizzare helper/file esclusi).
- **Tabella Bindings:** simbolo qualificato, file, `kind` (funzione/metodo/classe), spec collegata, stato risoluzione (`resolved`, `missing`, `ambiguous`), stato evidenza (`current`, `stale`, `unverified`), `dependency_coverage` (`full` / `partial`).
- **Vista Dettaglio Binding (`/bindings/{id}`):**
  - Confronto **Fingerprint corrente vs ultimo verificato** (`source_hash`, `ast_hash`, `signature_hash`, `dependency_hash`, `spec_hash`, `model_hash`, `test_hash`) con motivo dell'eventuale invalidazione.
  - Elenco delle dipendenze dirette e note che incidono sul fingerprint composito (e segnalazione se l'analisi è conservativa/parziale).
  - **Anteprima sorgente read-only:** mostra il frammento del simbolo nel file del progetto (con rigoroso controllo anti path-traversal entro la root autorizzata).
  - In caso di simbolo `missing` o `ambiguous`: evidenzia candidati proposti dall'adapter (senza ricollegare automaticamente).

---

<a id="47-workflows--tasks-workflows-tasksid"></a>
### 4.7 Workflows & Tasks (`/workflows`, `/tasks/{id}`)

**Scopo:** dare visibilità completa sia ai processi configurati sia all'avanzamento reale dei task portati avanti dagli agenti, inclusi i checkpoint e i gate umani.

**Due viste principali:**
1. **Catalogo Workflows (`/workflows`):**
   - Elenco definizioni di workflow (`feature`, `bugfix`, `refactor`, personalizzati) con revisione e stato.
   - **Diagramma a stati Mermaid** della macchina a stati (fasi, transizioni condizionali, cicli di ritorno, stati terminali).
   - Ispezione singola fase: istruzioni associate, contesto previsto, output attesi e classificazione dei gate (`advisory`, `expected`/attestazione agente, `verified`/oggettivo, `human_approval`/notifica frontend).
2. **Elenco e Dettaglio Task (`/tasks/{id}`):**
   - Lista task filtrabili (`active`, `completed`, `cancelled`, `blocked_on_approval`).
   - **Scheda Task:** obiettivo, workflow e revisione fissata all'avvio, fase corrente, spec coinvolte (`affected_specs`), attività pendenti (`pending`), ultimo `spec run`.
   - **Nessuna percentuale finta:** per workflow con cicli mostra il diagramma con la fase corrente evidenziata e il conteggio dei checkpoint/iterazioni, non una barra percentuale ingannevole.
   - **Timeline delle transizioni:** cronologia ordinata di ogni passaggio (`from → to`), motivo/predicato soddisfatto, distinzione visiva tra gate verificati da `spec run`, attestazioni dell'agente e approvazioni umane.
   - **Sezione Gate Umani / Approvazioni del Task:** elenca le richieste di approvazione collegate a questo task (pendenti e risolte) con link diretto a `/approvals/{id}`.

---

<a id="48-instructions--governance-instructions"></a>
### 4.8 Instructions & Governance (`/instructions`)

**Scopo:** rendere trasparenti, ricercabili e governabili le regole operative fornite agli agenti (`AGENTS.md` dinamico), l'inventario delle protezioni e i criteri che attivano le approvazioni nel frontend.

**Componenti (organizzati in 3 tab):**
1. **Catalogo Istruzioni:**
   - Filtri per categoria (`best_practice`, `user_preference`, `coding_convention`, `architectural_rule`, `formalization_guideline`, ecc.), priorità (`required`, `preference`, `suggestion`), scope (linguaggio, componente, workflow, fase) e stato.
   - Evidenziazione di conflitti rilevati (`W604`).
   - Simulatore **«Anteprima contesto `spec guide` / `spec instructions query`»**: permette all'utente di scegliere linguaggio + componente + fase e vedere esattamente quali istruzioni riceverebbe l'agente.
2. **Mappa Governance:**
   - Albero/lista di tutte le entità con policy `approval_required` (o `immutable` se abilitato), mostrando dove la policy è dichiarata e dove è ereditata.
   - Storico dei warning di governance (`W601`, `W602`, `W603`) rilevati anche da modifiche dirette ai file fuori dalla CLI.
3. **Regole di Notifica e Approvazione:**
   - Tabella chiara delle categorie del sistema HITL (§3.2) che indica per ciascuna se è impostata su `approval_gated` (richiede notifica e approvazione frontend), `advisory` (solo warning) o `auto`.

---

<a id="49-verification--runs-verification-runsid"></a>
### 4.9 Verification & Runs (`/verification`, `/runs/{id}`)

**Scopo:** consultare lo storico completo delle compilazioni `spec run`, esaminare errori e controesempi e (opzionalmente) avviare una verifica completa dalla UI.

**Componenti:**
- **Barra di stato e controllo:** confronta *Current workspace snapshot*, *Last run* e *Last verified run*.
- **Pulsante opzionale «Esegui `spec run`» (Fase 4B):** avvia la pipeline completa del service layer (inclusa sempre la suite di test applicativa, mai una versione ridotta) in un background job controllato con streaming incrementale dei log, timeout e pulsante Annulla. Disabilitato in modalità `--read-only`.
- **Grafici storici (ECharts):**
  - Esito run nel tempo (pass/fail/error).
  - Durata per fase della pipeline (struttura, binding, Lean, conformità, test applicativi).
  - Andamento invalidazioni e mismatch nel tempo.
- **Tabella Storico Run:** Run ID, timestamp, snapshot, durata, esito globale, stato per singolo check (`structure`, `bindings`, `lean_build`, `required_proofs`, `axiom_policy`, `conformance`, `application_tests`), flag `lock_updated`.
- **Vista Dettaglio Run (`/runs/{id}`):**
  - Griglia di stato dei 7 check indipendenti (es. prove Lean `passed` e test applicativi `failed` visibili contemporaneamente).
  - **Pannello Diagnostica Tipizzata:** filtrabile per severità (`error`, `warning`) e codice (`E101`–`E703`, `W*`), con link all'entità, motivo e azione suggerita.
  - **Controesempi riproducibili:** per mismatch modello↔codice (`E405`) o property-based testing, mostra input, valore atteso dal modello Lean e valore effettivo del codice.
  - **Riepilogo suite applicativa:** contatori `passed / failed / skipped / errors`, comando eseguito e log collassabile (con mascheramento dati sensibili).

---

<a id="410-ricerca-unificata-search"></a>
### 4.10 Ricerca Unificata (`/search`)

**Scopo:** offrire all'utente umano gli stessi motori di ricerca utilizzati dagli agenti (esatta, strutturata, full-text FTS5 e semantica opzionale).

**Componenti:**
- **Barra di ricerca globale** con selettore modalità (`Auto / Ibrida`, `Esatta (ID/Simbolo)`, `Full-text FTS5`, `Semantica` se backend configurato).
- **Pannello filtri faccettati:** `kind`, `scope`, `status`, `effective_policy`, `verification_status`, intervallo revisioni/date.
- **Lista risultati:** per ciascun risultato mostra ID, titolo, badge `kind`, badge `policy`, stato verifica, snippet evidenziato con indicazione del motore che lo ha trovato (es. `FTS5` vs `Semantico`) e link diretto alla pagina di dettaglio.
- **Azione «Esporta vista dei risultati»:** rimanda a `/docs` pre-filtrato sullo scope/ID dei risultati correnti, dichiarando esplicitamente che la vista è un sottoinsieme parziale.

---

<a id="411-documentazione--report-docs"></a>
### 4.11 Documentazione & Report (`/docs`)

**Scopo:** consultare ed esportare documentazione e grafici umani compilati deterministicamente dalla IR, senza mantenere un corpus documentale parallelo.

**Componenti:**
- **Selettore Vista / Report:**
  - `Project Overview`
  - `Specifications` (gerarchia requisiti/contratti/invarianti)
  - `Architecture Report` (componenti, decisioni, relazioni)
  - `Formal Report` (modelli Lean, enunciati, assunzioni, prove)
  - `Traceability Report` (matrice spec → Lean → codice → test)
  - `Governance & Approvals Report` (policy effettive e storico decisioni di approvazione)
  - `Verification Report` (ultima run o run selezionata)
  - `Workflow Documentation`
- **Filtri di generazione:** `scope`, `entity_id`, profondità, `run_id` / revisione.
- **Anteprima Live sicura:** rendering HTML/Markdown sanitizzato + diagrammi Mermaid integrati, con header di **provenienza e freschezza** (snapshot sorgente, timestamp di generazione, eventuale avviso di dati incompleti o non verificati).
- **Azioni Export:** scarica o salva in `docs/generated/` nei formati `Markdown`, `HTML`, `Mermaid`, `DOT`, `SVG`.

---

<a id="5-reattivita-concorrenza-e-contratti-con-il-service-layer"></a>
## 5. Reattività, concorrenza e contratti con il Service Layer

### 5.1 Nuovi servizi richiesti dal frontend

Oltre a `SpecificationService`, `CompilationService`, `WorkflowService` e `ContextService` definiti nella specifica principale, il frontend richiede contratti espliciti nel service layer per il sistema HITL:

```python
from typing import Protocol


class ApprovalService(Protocol):
    def create_request(self, request): ...
    def list_requests(self, *, status=None, category=None, task_id=None): ...
    def get_request(self, approval_id: str): ...
    def check_freshness(self, approval_id: str): ...
    def approve(self, approval_id: str, *, note: str | None = None): ...
    def reject(self, approval_id: str, *, reason: str): ...
    def request_changes(self, approval_id: str, *, feedback: str): ...


class NotificationService(Protocol):
    def list_notifications(self, *, unread_only: bool = False): ...
    def mark_read(self, notification_id: str): ...
    def subscribe(self, callback): ...
```

### 5.2 Reattività e sincronizzazione CLI ↔ Frontend

- **[R] Notifiche quasi istantanee:** quando un agente invoca un comando CLI che crea un `ApprovalRequest` o completa un `spec run`, il frontend aperto deve ricevere l'aggiornamento senza ricaricare manualmente la pagina.
- **[P] Meccanismo locale:** combinazione di watcher sul filesystem (Watchdog o polling leggero di un file/tabella di revisione `.spec/cache/` / `.spec/approvals/`) con debounce e lettura solo dopo commit atomico, così da non osservare mai scritture multi-file parziali.
- **[R] Operazioni lunghe non bloccanti:** l'esecuzione di `spec run` o l'applicazione di modifiche pesanti avviene in worker/thread/subprocess controllato fuori dall'event loop principale di NiceGUI, così che la navigazione e le altre notifiche restino reattive.

### 5.3 Modalità `--read-only`

Avviando `spec dashboard --read-only`:
- Tutte le pagine di consultazione, ricerca, grafo e preview documentazione restano pienamente operative.
- Le azioni mutative — **Approva e applica**, **Rifiuta**, **Richiedi modifiche**, **Esegui `spec run`** ed eventuali futuri editor — vengono disabilitate sia a livello UI sia rifiutate a livello Service Layer.

---

<a id="6-sicurezza-fedelta-dei-dati-e-requisiti-non-funzionali"></a>
## 6. Sicurezza, fedeltà dei dati e requisiti non funzionali

- **Rete:** binding predefinito su `127.0.0.1` con porta configurabile (`--port`). L'esposizione remota/multiutente è fuori perimetro MVP e richiederebbe autenticazione e protezioni CSRF/origin dedicate.
- **Anti-XSS e contenuti non fidati:** tutto il testo proveniente da specifiche, motivazioni dell'agente, diff, messaggi di test, codice sorgente e log deve essere renderizzato con escaping/sanitizzazione rigorosa (nessun HTML/script raw arbitrario).
- **Prompt injection / confusione visiva:** la pagina `/approvals` deve separare graficamente la **motivazione scritta dall'agente** (testo non fidato) dal **diff calcolato deterministicamente dal service layer** e dal **comando effettivo che verrà eseguito**, così che una motivazione persuasiva non possa mascherare una modifica diversa nel payload.
- **Path traversal e segreti:** l'anteprima del codice in `/bindings` accetta solo percorsi canonici interni alla root del progetto; log e controesempi applicano filtri/redaction configurabili per non esporre credenziali o variabili d'ambiente sensibili.
- **Scalabilità UI:** paginazione lato service layer per elenchi lunghi (`specs`, `bindings`, `runs`, `approvals`), caricamento incrementale del Knowledge Graph e virtualizzazione delle tabelle grandi.

---

<a id="7-roadmap-frontend-e-criteri-di-accettazione"></a>
## 7. Roadmap frontend e criteri di accettazione

### 7.1 Fasi di rilascio del frontend

- **Fase 4A (MVP Operativo):**
  - App Shell + Centro Notifiche + Toast real-time.
  - Pagine: **Overview (`/`)**, **Approvazioni & Notifiche (`/approvals`)** con Diff Viewer Prima/Dopo e flusso Approve/Reject per `spec_modification`, **Specifications (`/specs`)**, **Knowledge Graph (`/graph`)**, **Lean (`/lean`)**, **Bindings (`/bindings`)**, **Workflows & Tasks (`/workflows`, `/tasks/{id}`)**, **Verification (`/verification`, `/runs/{id}`)**, **Search (`/search`)**.
- **Fase 4B (Estensione Governance, Report e Azioni):**
  - Pagine: **Instructions & Governance (`/instructions`)** e **Documentation & Reports (`/docs`)**.
  - Estensione del sistema approvazioni a `formal_modification`, `process_modification`, `workflow_human_gate`, `high_impact_action` e `agent_decision_request`.
  - Avvio manuale di `spec run` con streaming log dalla pagina Verification.
- **Fase 4C (Raffinamenti):**
  - Editing visuale opzionale di spec/istruzioni/workflow tramite service layer.
  - Esportazioni avanzate (SVG/PDF), filtri salvati, notifiche desktop opzionali (in modalità `--native`).

### 7.2 Matrice dei criteri di accettazione del frontend

| ID | Requisito | Criterio di accettazione minimo |
|---|---|---|
| FE-01 | Avvio opzionale | `spec dashboard` avvia la UI locale su `127.0.0.1`; la CLI funziona anche senza `groundcontrol[ui]` |
| FE-02 | Notifica approvazione live | Un comando agente su spec `approval_required` crea un `ApprovalRequest` e fa apparire toast + badge nel frontend senza reload manuale |
| FE-03 | Diff comparativo Prima/Dopo | `/approvals/{id}` mostra chiaramente valori vecchi vs proposti, motivazione agente separata dal payload reale e analisi d'impatto |
| FE-04 | Esecuzione solo dopo consenso | Prima del clic su «Approva e applica» la spec non cambia; dopo il clic il comando viene eseguito atomicamente e l'esito è visibile sia in UI sia alla CLI |
| FE-05 | Rifiuto e feedback | Cliccando «Rifiuta» o «Richiedi modifiche», lo stato autorevole resta invariato e la motivazione strutturata viene restituita all'agente |
| FE-06 | Protezione anti-stale | Se la spec cambia prima dell'approvazione, la richiesta viene marcata `stale` e l'applicazione viene bloccata con segnalazione di conflitto |
| FE-07 | Generalizzazione categorie | La stessa coda `/approvals` supporta almeno una seconda categoria oltre `spec_modification` (es. `workflow_human_gate` o `process_modification`) |
| FE-08 | Fedeltà stato verifiche | Una modifica post-run marca lo stato `STALE` in header e Overview; nessuna percentuale aggregata di correttezza viene mostrata |
| FE-09 | Tracciabilità completa | Da una spec in `/specs/{id}` è possibile raggiungere modello Lean, codice in `/bindings/{id}`, grafo in `/graph` e ultima run in `/runs/{id}` |
| FE-10 | Sicurezza contenuti | Script HTML/JS inseriti in campi di spec, motivazioni o log vengono neutralizzati nel rendering e nei diff |
| FE-11 | Modalità read-only | Con `--read-only` tutte le viste sono navigabili e le azioni di approvazione/esecuzione sono disabilitate sia in UI sia nel service layer |
