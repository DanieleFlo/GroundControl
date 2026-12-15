# GroundControl — Specifica tecnica e funzionale del progetto

> Infrastruttura machine-first per lo sviluppo software guidato da agenti AI, con specifiche strutturate, formalizzazione in Lean 4, verifica continua, governance dichiarativa, workflow configurabili e dashboard per gli esseri umani.

| Metadato | Valore |
|---|---|
| Stato | Bozza consolidata di progettazione |
| Versione del documento | 0.1.0 |
| Nome del progetto | `GroundControl` |
| Linguaggio della libreria | Python |
| Interfaccia primaria | CLI con Typer |
| Formalizzazione | Lean 4 |
| Interfaccia umana | NiceGUI |
| Destinatari | Sviluppatori, manutentori e agenti di coding AI |
| Fonte | Requisiti e decisioni emersi nella discussione di progetto |

## Convenzioni di lettura

Questo documento definisce la visione complessiva della libreria, il suo comportamento, le responsabilità dei componenti, i contratti delle interfacce e le principali decisioni da prendere prima dell'implementazione. Non descrive un prodotto già implementato.

- **[R] Requisito:** elemento esplicitamente richiesto dall'utente o direttamente necessario per rispettare un requisito espresso.
- **[P] Proposta:** soluzione architetturale consigliata per realizzare i requisiti; può essere modificata senza alterare la visione del progetto.
- **[D] Decisione aperta:** aspetto che richiede sperimentazione o scelta condivisa.
- **[N] Non obiettivo:** funzionalità volutamente esclusa dal perimetro corrente.

I nomi delle classi, i comandi CLI, gli schemi JSON, i codici diagnostici e la struttura delle directory sono contratti proposti, non API già esistenti. Gli esempi Lean sono illustrativi e non sono stati compilati per la redazione di questo documento. Le metriche eventualmente mostrate sono esempi, non risultati sperimentali.

Il documento stesso è scritto in Markdown per essere letto da un essere umano e fungere da base di progettazione. Ciò non implica che Markdown debba essere il formato primario della conoscenza gestita dal prodotto.

## Indice

1. [Visione, problemi e obiettivi](#1-visione-problemi-e-obiettivi)
2. [Principi fondamentali e non obiettivi](#2-principi-fondamentali-e-non-obiettivi)
3. [Attori, responsabilità e confini di fiducia](#3-attori-responsabilita-e-confini-di-fiducia)
4. [Architettura generale](#4-architettura-generale)
5. [Specification IR e modello della conoscenza](#5-specification-ir-e-modello-della-conoscenza)
6. [Persistenza, versionamento e indicizzazione](#6-persistenza-versionamento-e-indicizzazione)
7. [Grafo, gerarchia e analisi di impatto](#7-grafo-gerarchia-e-analisi-di-impatto)
8. [Binding al codice e fingerprint](#8-binding-al-codice-e-fingerprint)
9. [Lean 4 e formalizzazione](#9-lean-4-e-formalizzazione)
10. [Conformità tra modello e implementazione](#10-conformita-tra-modello-e-implementazione)
11. [Compilatore delle specifiche](#11-compilatore-delle-specifiche)
12. [Esecuzione dei test e gestione delle evidenze](#12-esecuzione-dei-test-e-gestione-delle-evidenze)
13. [Governance dichiarativa](#13-governance-dichiarativa)
14. [Instruction Engine e bootstrap degli agenti](#14-instruction-engine-e-bootstrap-degli-agenti)
15. [Workflow Engine](#15-workflow-engine)
16. [Ricerca e Context Engine](#16-ricerca-e-context-engine)
17. [Contratti CLI e service layer](#17-contratti-cli-e-service-layer)
18. [Generazione della documentazione umana](#18-generazione-della-documentazione-umana)
19. [Dashboard NiceGUI](#19-dashboard-nicegui)
20. [Esempi end-to-end](#20-esempi-end-to-end)
21. [Stack e struttura della repository](#21-stack-e-struttura-della-repository)
22. [Qualità, sicurezza e requisiti non funzionali](#22-qualita-sicurezza-e-requisiti-non-funzionali)
23. [Strategia di test della libreria e benchmark](#23-strategia-di-test-della-libreria-e-benchmark)
24. [Roadmap e perimetro MVP](#24-roadmap-e-perimetro-mvp)
25. [Registro delle decisioni e criticità](#25-registro-delle-decisioni-e-criticita)
26. [Matrice dei requisiti e criteri di accettazione](#26-matrice-dei-requisiti-e-criteri-di-accettazione)
27. [Glossario](#27-glossario)

---

<a id="1-visione-problemi-e-obiettivi"></a>
## 1. Visione, problemi e obiettivi

### 1.1 Visione del prodotto

GroundControl è una libreria Python installabile all'interno di un progetto software esistente o nuovo. Espone una CLI, ottimizzata per gli agenti AI, attraverso la quale è possibile creare, interrogare, mantenere e verificare la conoscenza di un progetto e il processo con cui tale progetto viene sviluppato.

La conoscenza non è soltanto una documentazione descrittiva. Comprende requisiti, regole di business, contratti, invarianti, decisioni architetturali, relazioni, riferimenti al codice, modelli matematici, teoremi, risultati delle verifiche, istruzioni operative, politiche di modifica e stato dei task.

L'agente AI deve poter operare sul progetto senza essere costretto a leggere ogni documento, senza dover ricostruire ripetutamente il contesto e senza affidarsi esclusivamente al proprio ragionamento informale per stabilire se una soluzione è coerente.

La libreria fornisce un protocollo di lavoro, ma non è essa stessa un agente AI. L'agente rimane esterno e può essere sostituito senza dover cambiare l'infrastruttura di conoscenza.

Il software sviluppato mediante questo sistema viene concettualmente rappresentato da:

```text
Software = (S, L, C, T, B, I, W, G, E)

S = specifiche e conoscenza progettuale
L = modelli, teoremi e dimostrazioni Lean
C = codice applicativo
T = test del progetto e verifiche di conformità
B = binding tra specifiche, modelli e codice
I = istruzioni persistenti per gli agenti
W = workflow, task e stato operativo
G = politiche dichiarative di governance
E = evidenze e risultati di verifica
```

La validità di una revisione non è una proprietà del solo codice: dipende anche dalle specifiche applicabili, dai risultati delle verifiche e dalle evidenze disponibili. Questo non significa che la libreria possa certificare la correttezza universale di un programma arbitrario.

### 1.2 Problemi da risolvere

| Problema | Conseguenza nello sviluppo con LLM | Risposta del progetto |
|---|---|---|
| Documentazione lunga e dispersiva | Consumo di token, contesto irrilevante, informazioni perse | Conoscenza atomica, query e recupero selettivo |
| Documentazione non aggiornata | L'agente implementa comportamenti sulla base di informazioni obsolete | Binding, revisioni, fingerprint e invalidazione |
| Specifiche ambigue o implicite | Interpretazioni divergenti tra agenti e sessioni | Specifiche strutturate, contratti e invarianti |
| Bug logici nelle regole di business | Errori difficili da trovare attraverso soli esempi | Modelli eseguibili e prove Lean quando ragionevole |
| Divergenza fra modello e codice | Modello corretto ma implementazione errata | Test di conformità ed evidenze esplicite |
| Modifiche arbitrarie a requisiti stabili | L'agente altera l'intenzione dell'utente per semplificarsi il lavoro | Governance dichiarativa per specifiche e artefatti associati |
| Istruzioni ripetute in ogni chat | Costi di contesto e comportamento discontinuo | Instruction Engine e bootstrap persistente |
| Workflow dimenticato durante task lunghi | Fasi saltate, test non eseguiti, review assente | Workflow Engine e checkpoint |
| Mancanza di visibilità per gli umani | Difficoltà nel comprendere il sistema e il lavoro svolto | Rendering e dashboard NiceGUI |

### 1.3 Obiettivi funzionali primari

- [R] Rendere la conoscenza del progetto facilmente creabile, modificabile e interrogabile mediante CLI da agenti LLM.
- [R] Ottimizzare il formato della conoscenza per elaborazione automatica e consumo di contesto, non per la lettura diretta umana.
- [R] Collegare le specifiche foglia a entità concrete del codice, come funzioni, metodi e classi, rilevando modifiche e potenziali divergenze.
- [R] Consentire all'agente di scrivere specifiche e Lean come rappresentazioni complementari, prima di implementare la logica applicativa quando possibile.
- [R] Fornire un comando centrale di compilazione delle specifiche che esegua verifiche strutturali, logiche e di aderenza, oltre alla suite di test applicativa a ogni invocazione.
- [R] Esporre una gerarchia di modificabilità delle specifiche che guidi l'agente nella richiesta di autorizzazione all'utente senza imporre un meccanismo tecnico di autorizzazione.
- [R] Consentire a utente e agente di definire workflow personalizzati e recuperare progressivamente le istruzioni relative alla fase corrente.
- [R] Rendere interrogabili le best practice, le preferenze e le istruzioni normalmente contenute in file come `AGENTS.md`.
- [R] Generare documentazione e grafici per gli esseri umani a partire dalla conoscenza machine-first.
- [R] Offrire una dashboard NiceGUI per osservare, esplorare e ricercare la conoscenza e lo stato del progetto.

### 1.4 Risultati attesi e misurabilità

Il progetto mira a ridurre token consumati, tempo di ricostruzione del contesto, errori logici, regressioni, divergenza tra specifiche e codice e ripetizione delle istruzioni operative. Si tratta di obiettivi da misurare sperimentalmente: non è garantito a priori che l'overhead di formalizzazione e manutenzione sia inferiore al beneficio in tutti i progetti.

---

<a id="2-principi-fondamentali-e-non-obiettivi"></a>
## 2. Principi fondamentali e non obiettivi

| Principio | Interpretazione operativa |
|---|---|
| Machine-first | La rappresentazione primaria è ottimizzata per query, modifica, validazione e scambio strutturato con gli agenti. |
| Human-readable on demand | Documentazione, diagrammi e dashboard derivano dalla conoscenza primaria. Non richiedono un secondo corpus documentale mantenuto a mano. |
| Spec-first | L'intenzione e i vincoli vengono esplicitati prima delle modifiche implementative, secondo il workflow configurato. |
| Formal reasoning | Lean rende verificabile una parte della logica, con fedeltà concreta proporzionata al beneficio. |
| Code-bound | Le specifiche di basso livello sono collegate ai simboli del codice e a revisioni osservate. |
| Continuous verification | Il ciclo di modifica termina quando i controlli previsti risultano soddisfatti, non quando l'agente afferma di aver terminato. |
| Advisory governance | L'autorizzazione è un'indicazione per il comportamento dell'agente, non un access control. |
| Configurable process | L'utente definisce insieme all'agente le fasi, le condizioni e le istruzioni del lavoro. |
| Progressive disclosure | L'agente riceve solo il contesto e le istruzioni necessari, con priorità ai vincoli obbligatori. |
| Agent-agnostic | Il core non richiede un particolare LLM, un SDK di agenti o un provider di inferenza. |
| Local-first | [P] La conoscenza e le verifiche sono utilizzabili nella repository locale, senza servizi esterni obbligatori. |
| Deterministic core | [P] Validazione, diagnostica, rendering e gestione dello stato non richiedono generazione da parte di un LLM interno. |
| Explicit guarantees | Il sistema distingue prove matematiche, test, binding e attestazioni dell'agente. |

### 2.1 Non obiettivi espliciti

- [N] Non realizzare un transpiler automatico Python → Lean o Lean → Python. L'agente scrive entrambe le rappresentazioni direttamente.
- [N] Non creare un DSL logico proprietario che duplichi Lean.
- [N] Non formalizzare obbligatoriamente tutto il codice o ogni dettaglio infrastrutturale.
- [N] Non garantire automaticamente che codice arbitrario e modello Lean siano matematicamente equivalenti.
- [N] Non implementare un sistema RBAC, utenti, password, token o registri obbligatori delle approvazioni per la governance delle specifiche.
- [N] Non impedire tecnicamente all'agente di modificare una specifica protetta per il solo fatto che richiede autorizzazione.
- [N] Non diventare un orchestratore che invoca LLM, gestisce chat o decide autonomamente le azioni dell'agente.
- [N] Non pretendere di verificare il ragionamento interno dell'LLM o l'effettiva qualità di una review sulla base di una dichiarazione.
- [N] Non utilizzare la dashboard come fonte primaria della conoscenza o come requisito runtime per la CLI.
- [N] Non presentare una percentuale aggregata di «correttezza del software» che confonda copertura, test e prove.

---

<a id="3-attori-responsabilita-e-confini-di-fiducia"></a>
## 3. Attori, responsabilità e confini di fiducia

### 3.1 Utente umano

Definisce l'intenzione progettuale, le regole stabili, le preferenze operative, i workflow e le politiche di modifica. Può consultare il progetto mediante la dashboard o i documenti generati. Decide se concedere una modifica quando l'agente chiede autorizzazione. Può scegliere quali parti del dominio meritano formalizzazione e quali verifiche devono risultare obbligatorie.

### 3.2 Agente AI esterno

Interpreta la richiesta, consulta la guida, seleziona il workflow appropriato, recupera il contesto, identifica le specifiche coinvolte, applica la governance, scrive o modifica specifiche e Lean, implementa test e codice, esegue le verifiche, analizza la diagnostica e corregge il lavoro. Registra i risultati e aggiorna lo stato operativo secondo le istruzioni configurate.

L'agente deve chiedere all'utente prima di modificare una specifica che richiede autorizzazione. La richiesta deve spiegare quale vincolo verrebbe modificato, perché, quale sarebbe la modifica e quali effetti sono prevedibili. Non deve dedurre un'autorizzazione dal fatto che il compilatore accetta la modifica.

### 3.3 Libreria GroundControl

Conserva i dati, espone API e CLI, risolve relazioni e policy, scandisce le fasi, esegue i controlli configurati, registra le evidenze e rende la conoscenza consultabile. Non sceglie autonomamente come implementare una funzionalità. Può segnalare conflitti e potenziali problemi, ma non interpreta in modo infallibile requisiti in linguaggio naturale.

### 3.4 Lean, test runner e adapter

Lean verifica definizioni e prove secondo la propria logica. I test runner eseguono i test e riportano l'esito. Gli adapter estraggono informazioni dal linguaggio applicativo e gestiscono eventuali confronti tra implementazione e modello. Ciascuno fornisce una categoria di evidenza, senza sostituire le altre.

### 3.5 Confini delle garanzie

L'utente controlla l'intenzione; l'agente propone e realizza; la libreria verifica ciò che è oggettivamente controllabile. Le prove Lean riguardano il modello e le proprietà effettivamente enunciate. I test riguardano i casi eseguiti. I fingerprint riguardano integrità e revisione. La governance indica la condotta attesa, ma non costituisce enforcement. Anche le istruzioni memorizzate nella repository non possono sovrascrivere policy di sicurezza e autorizzazioni della piattaforma sulla quale opera l'agente.

---

<a id="4-architettura-generale"></a>
## 4. Architettura generale

```mermaid
flowchart TD
    AG[Agente AI esterno] <--> CLI[CLI Python / Typer]
    HU[Utente umano] <--> GUI[Dashboard NiceGUI]
    HU <--> AG
    CLI <--> SVC[Service layer Python]
    GUI <--> SVC
    SVC <--> SPEC[Specification IR]
    SVC <--> INS[Instruction Engine]
    SVC <--> WF[Workflow Engine]
    SVC <--> GOV[Governance Engine]
    SPEC <--> KG[Knowledge Graph]
    INS <--> KG
    WF <--> KG
    GOV <--> KG
    SVC <--> CTX[Context / Retrieval Engine]
    CTX <--> KG
    SVC <--> COMP[Spec Compiler]
    COMP <--> BIND[Binding Engine]
    COMP <--> LEAN[Lean Verification]
    COMP <--> TEST[Test / Conformance Runner]
    BIND <--> CODE[Codice sorgente]
    LEAN <--> FORM[File Lean]
    TEST <--> CODE
    COMP --> EVID[Evidence Store]
    KG <--> STORE[Storage autorevole / indici]
    EVID <--> STORE
    SVC --> REND[Rendering Engine]
    REND --> DOC[Documenti e grafici umani]
```

### 4.1 Responsabilità dei componenti

| Componente | Responsabilità principale | Non deve occuparsi di |
|---|---|---|
| CLI | Parsing comandi, input/output machine-first, exit code | Implementare logica di dominio duplicata |
| Service layer | Casi d'uso condivisi, transazioni, coordinamento | Dipendere da Typer o NiceGUI |
| Specification Engine / IR | Schema, nodi, relazioni, revisioni e validazione | Tradurre automaticamente Python in Lean |
| Storage | Persistenza, atomicità, migrazioni | Decidere la correttezza semantica |
| Knowledge Graph | Navigazione, dipendenze, impatto, copertura | Dare per certa una dipendenza inferita |
| Retrieval / Context | Ricerca, selezione, ordinamento, budget | Omettere silenziosamente vincoli obbligatori |
| Binding Engine | Identità dei simboli e fingerprint | Attestare correttezza sulla base del solo hash |
| Compiler | Pianificazione controlli, esecuzione e diagnostica | Riscrivere autonomamente le specifiche |
| Formal Engine | Build Lean, controllo delle prove e delle dipendenze | Sostenere che una prova del modello verifichi il sorgente |
| Testing Engine | Test applicativi, contratti, conformità | Saltare test perché Lean è fallito |
| Governance | Policy effettive e warning | Verificare o imporre l'autorizzazione umana |
| Instructions | Best practice, scope, priorità, recupero | Leggere automaticamente altre chat |
| Workflow | Definizioni, fasi, transizioni, checkpoint | Chiamare direttamente un LLM |
| Rendering | Viste e documenti derivati | Creare una fonte documentale parallela |
| Dashboard | Osservazione e interazione per esseri umani | Reimplementare il core o aggirare le policy |

### 4.2 Dipendenze interne

[P] Applicare una direzione di dipendenza chiara: modelli di dominio e contratti non dipendono dagli adapter UI; il service layer coordina le operazioni; adapter concreti dipendono dalle interfacce del core. CLI e dashboard usano direttamente il service layer, non subprocessi reciproci. La verifica Lean e i test esterni possono usare subprocessi controllati. Il renderer legge dati attraverso servizi o snapshot, senza diventare proprietario delle informazioni.

### 4.3 Flussi di lettura e scrittura

Una lettura (`get`, `query`, `context`, `guide`, pagina dashboard) risolve il progetto, carica una revisione coerente, interroga gli indici o il grafo e restituisce una vista. Una scrittura (`node update`, `edge add`, aggiornamento di un workflow) valida lo schema, calcola l'impatto e la governance, salva atomicamente la modifica, invalida gli indici e le evidenze pertinenti e restituisce diagnostica. Una compilazione opera su uno snapshot identificabile e registra l'esito soltanto per tale snapshot.

---
<a id="5-specification-ir-e-modello-della-conoscenza"></a>
## 5. Specification IR e modello della conoscenza

### 5.1 Perché una IR machine-first

[R] L'agente non deve mantenere principalmente lunghi documenti discorsivi. Deve interagire con unità di conoscenza strutturate, granulari, identificabili e referenziabili. La leggibilità manuale dei file di storage è un obiettivo secondario rispetto a precisione, interrogabilità, coerenza e facilità di modifica automatica.

La IR è una rappresentazione intermedia semantica del progetto; non è il linguaggio formale delle espressioni matematiche. Quella responsabilità appartiene a Lean. La IR può contenere testo naturale conciso quando necessario a esprimere intenzioni, motivazioni o requisiti non formalizzabili, senza imporre un formato documentale pensato per le persone.

È importante distinguere la dimensione del dato su disco dalla dimensione del contesto in token: un formato binario compatto non implica un output compatto per un LLM, e un campo breve ma ambiguo può richiedere più interazioni. Il formato di storage, il modello in memoria e il formato di risposta CLI sono indipendenti.

### 5.2 Tipologie di entità

[P] Il seguente vocabolario iniziale deve poter evolvere senza rompere le revisioni esistenti. Non tutti i nodi devono avere gli stessi campi.

| Tipo | Significato | Esempio |
|---|---|---|
| `project` | Radice logica della conoscenza | Wallet |
| `domain` | Area di business o dominio | Payments |
| `module` / `component` | Componente software o logico | Transfer service |
| `concept` | Concetto di dominio e terminologia | Available balance |
| `requirement` | Comportamento funzionale o non funzionale richiesto | Rifiutare importi negativi |
| `spec` | Unità di comportamento atteso, aggregata o foglia | Trasferimento tra conti |
| `contract` | Input, output, errori, pre/postcondizioni e comportamento | `wallet.transfer` |
| `invariant` | Proprietà che deve rimanere vera nel dominio dichiarato | Conservazione della somma |
| `constraint` | Vincolo applicativo, tecnico o architetturale | Valuta in centesimi interi |
| `decision` | Scelta progettuale e motivazione | Nessun float nei saldi |
| `symbol` | Entità del codice sorgente, risolta da un adapter | `wallet.transfer` |
| `formal_model` | Riferimento a un modello/definizione Lean | `Wallet.transfer` |
| `theorem` | Riferimento a una proprietà formale | `Wallet.transfer_conserves` |
| `test` | Riferimento a un test o una suite | `tests/test_wallet.py` |
| `instruction` | Preferenza o regola operativa per l'agente | Non modificare invarianti protetti |
| `workflow` | Processo di sviluppo configurato | Feature development |
| `task` | Istanza di un workflow | Implementare un trasferimento |
| `evidence` | Risultato di verifica, con revisione osservata | 32 prove controllate |

Le ultime tipologie possono essere memorizzate in collezioni specializzate anziché in una singola tabella generica, mantenendo identificatori e riferimenti navigabili attraverso la stessa API. I risultati storici possono essere indicizzati senza trasformarli tutti in nodi del grafo principale.

### 5.3 Identità e revisione

Ogni entità deve avere un identificativo stabile, distinto dal nome, dal percorso, dal contenuto e dal fingerprint della revisione. Gli ID non devono essere riciclati dopo eliminazione. [P] Possono essere UUID oppure identificativi brevi tipizzati (`S042`, `I025`, `W003`) con una strategia che eviti collisioni tra branch. Il formato definitivo è aperto.

Campi concettuali comuni: `id`, `kind`, `schema_version`, `revision`, `status`, `scope`, `payload`, `policy`, `provenance`. Il payload è tipizzato a seconda del kind; i metadati temporali e di presentazione devono poter essere esclusi dagli hash semantici quando appropriato.

Gli stati di ciclo di vita potrebbero essere `draft`, `active`, `deprecated`, `superseded`, `archived`. Lo stato di verifica è distinto dallo stato editoriale: una specifica attiva può essere non verificata o avere evidenze obsolete. Una specifica eliminata non deve lasciare riferimenti orfani senza una diagnostica esplicita.

### 5.4 Esempio di specifica foglia

```json
{
  "id": "S042",
  "kind": "contract",
  "schema_version": 1,
  "revision": 4,
  "status": "active",
  "scope": "wallet.transfer",
  "title": "Transfer between distinct accounts",
  "payload": {
    "intent": "Transfer an integer amount between two accounts",
    "inputs": ["src_balance", "dst_balance", "amount"],
    "behavior": [
      "Reject a negative amount or an invalid balance",
      "Reject amounts greater than the source balance",
      "On success, subtract from the source and add to the destination"
    ],
    "errors": ["invalid_input", "insufficient_funds"],
    "assumptions": ["Balances use exact integer minor currency units"],
    "out_of_scope": ["Database isolation", "Account identity validation"]
  },
  "policy": {"mode": "approval_required", "reason": "Stable financial rule"},
  "bindings": ["B042"],
  "formal_refs": ["L042", "P042", "P043"],
  "test_refs": ["T042"]
}
```

L'esempio usa JSON per illustrare la struttura, non per imporre un formato umano. I campi che nel modello definitivo risultassero duplicati rispetto alle relazioni del grafo devono essere normalizzati o generati come viste, evitando due fonti autorevoli. Per esempio, `formal_refs` può essere una proiezione degli archi `formalizes` e `verified_by` anziché un array persistito separatamente.

### 5.5 Granularità e copertura

[R] Le specifiche foglia devono poter essere vincolate a una funzione, metodo, classe o altra entità concreta. Le specifiche di alto livello descrivono il dominio, i componenti e gli invarianti globali; si decompongono in specifiche più concrete.

La relazione non è obbligatoriamente uno-a-uno: una funzione può implementare più requisiti; una specifica può richiedere più funzioni; una classe può avere un contratto di stato e metodi con contratti individuali. La decomposizione deve poter rappresentare entrambe le forme.

[P] La copertura dovrebbe essere configurabile per progetto, percorso, modulo e kind. Per esempio: tutti i simboli pubblici del dominio finanziario devono avere almeno una spec; le funzioni helper private possono essere coperte dal contratto di un simbolo superiore; le funzioni generate e i file vendor possono essere esclusi esplicitamente. La mancanza di copertura nel perimetro obbligatorio è un errore, mentre una copertura non richiesta non deve essere presentata come violazione.

Non si devono generare automaticamente specifiche prive di valore per soddisfare una metrica numerica. L'obiettivo è rendere il comportamento previsto rintracciabile, non descrivere ogni riga di codice.

### 5.6 CRUD e consistenza

Le operazioni create/read/update/delete devono validare schema, unicità, riferimenti, revisione attesa e integrità del grafo. L'update deve restituire gli ID interessati, le evidenze invalidate e i warning di governance. Il delete di un nodo referenziato deve fallire per integrità oppure richiedere una modifica batch esplicita delle relazioni; la governance da sola non deve mai causare un rifiuto.

[P] Supportare patch strutturate e batch atomici. Una richiesta può creare una spec, aggiungere due relazioni e collegare un riferimento Lean in un'unica transazione. Questo riduce chiamate CLI, evita stati intermedi incoerenti e facilita le modifiche da parte degli LLM. Le transazioni non devono impedire di registrare una spec ancora incompleta come bozza: la validità strutturale e la completezza richiesta per una compilazione finale sono condizioni distinte.

---

<a id="6-persistenza-versionamento-e-indicizzazione"></a>
## 6. Persistenza, versionamento e indicizzazione

### 6.1 Requisiti di storage

Lo storage deve supportare accessi granulari, modifica tramite API, query per attributi, relazioni, rilevamento delle revisioni, migrazioni e ricostruzione delle viste derivate. Deve essere possibile clonare un progetto e ricostruire la base di conoscenza senza richiedere servizi esterni o un dump dell'intero contesto di un agente.

La scelta di un formato machine-first non richiede necessariamente JSON, SQLite o un particolare database a grafo. Questi sono candidati da confrontare. [P] Per il primo prototipo: file JSON canonici granulari versionati in Git come fonte autorevole, modelli Python/Pydantic come rappresentazione in memoria, SQLite come indice locale ricostruibile. Tale scelta offre diff e merge per record, senza trattare la leggibilità umana dei file come obiettivo principale.

| Livello | Proposta | Autorità |
|---|---|---|
| Record e relazioni | JSON canonico, un record o piccoli shard per file | Fonte autorevole delle spec |
| Modelli Lean | File `.lean`, manifest e configurazione Lake | Fonte autorevole della logica formale |
| Codice e test | File del progetto | Fonte autorevole dell'implementazione |
| Configurazione / istruzioni / workflow | Record strutturati versionati | Fonte autorevole delle preferenze e policy |
| Indici | SQLite / FTS5, eventualmente vector index | Dati derivati, ricostruibili |
| Stato locale task | SQLite o file strutturati isolati per task/worktree | Stato operativo, esportabile |
| Evidenze | Lockfile e storico run, con fingerprint | Attestazioni di verifiche effettuate |
| Output umano | HTML, Markdown, SVG, report | Dati derivati, rigenerabili |

[D] Se la quantità di record, i conflitti di merge o le prestazioni rendono inadeguati i file granulari, valutare un database primario con export/import canonico e merge esplicito, oppure uno storage ibrido. La scelta va effettuata dopo benchmark, non per ottenere un'estetica di storage particolare.

### 6.2 Serializzazione canonica

Definire un algoritmo versionato che normalizzi codifica UTF-8, ordine delle chiavi, rappresentazione di numeri e valori null, ordinamento delle collezioni prive di semantica d'ordine e selezione dei campi inclusi negli hash. Le sequenze semanticamente ordinate non devono essere riordinate. `orjson` può essere usato come componente di serializzazione, ma la sola opzione di ordinamento delle chiavi non definisce da sé un protocollo canonico completo.

La revisione semantica non deve cambiare soltanto perché una rappresentazione viene reindentata. Un aggiornamento dello schema o della normalizzazione deve invece essere rilevabile e può richiedere una ricostruzione degli indici e delle evidenze.

### 6.3 Versionamento Git

[P] Versionare configurazione, record, relazioni, istruzioni, definizioni workflow, file Lean, test e sorgenti. Valutare il versionamento del lockfile come riepilogo verificato utile in CI e code review, evitando di versionare cache, indici, log voluminosi e stato temporaneo non necessario alla condivisione.

Il sistema deve rilevare anche le modifiche effettuate direttamente ai file, non solo quelle passate dalla CLI. Il comando `spec run` non può fidarsi esclusivamente del database di indicizzazione: deve confrontare lo snapshot con le sorgenti autorevoli oppure ricostruire le porzioni cambiate.

### 6.4 Concorrenza, atomicità e migrazioni

Le scritture devono essere atomiche rispetto ai lettori. [P] Usare transazioni SQLite per l'indice, un lock locale o un protocollo di scrittura journaled per i record multi-file, sostituzione atomica del lockfile e controllo di revisione ottimistico (`expected_revision`). Una singola `rename` non rende atomica una modifica che coinvolge molteplici file: serve una strategia di commit o recupero coerente.

Definire `schema_version`, migrazioni ripetibili, backup o rollback esplicito prima delle migrazioni distruttive e un comando diagnostico per verificare compatibilità del progetto. Gli adapter e le versioni degli algoritmi di fingerprint devono essere registrati.

---

<a id="7-grafo-gerarchia-e-analisi-di-impatto"></a>
## 7. Grafo, gerarchia e analisi di impatto

### 7.1 Grafo tipizzato

La conoscenza può essere rappresentata come un grafo diretto con nodi e archi tipizzati `G = (V, E)`. La gerarchia di decomposizione è una vista del grafo, non necessariamente l'intero grafo.

| Arco (direzione proposta) | Significato |
|---|---|
| `parent_of`: parent → child | Decomposizione gerarchica |
| `depends_on`: dependent → dependency | Una entità dipende da un'altra |
| `implements`: symbol → spec | Un simbolo realizza una specifica |
| `formalizes`: model → spec | Un modello formalizza il comportamento |
| `constrains`: invariant → target | Un invariante impone un vincolo |
| `verifies`: theorem/test → target | Una prova o un test verifica un target dichiarato |
| `refines`: concrete → abstract | Un elemento raffina un modello o requisito |
| `supersedes`: new → old | Una revisione o decisione sostituisce la precedente |
| `contradicts`: a → b | Conflitto dichiarato o rilevato |
| `applies_to`: instruction → target | Scope di un'istruzione |
| `affects`: task → entity | Entità interessata dal task |

Un arco può avere ID, tipo, origine, revisione, eventuale motivazione e metodo di rilevamento. Le relazioni esplicitamente dichiarate dall'agente vanno distinte da quelle inferite da adapter o ricerca semantica; una relazione inferita non è automaticamente una dipendenza dimostrata.

### 7.2 Gerarchia

La decomposizione delle specifiche deve essere aciclica. Le dipendenze trasversali possono contenere cicli legittimi, per esempio due funzioni mutuamente ricorsive. Non imporre un DAG all'intero sistema. [P] Per l'MVP un singolo genitore gerarchico per specifica semplifica l'ereditarietà della governance. Eventuale supporto a più genitori richiede una regola di risoluzione esplicita, preferibilmente conservativa.

```mermaid
flowchart TD
  A[Project] --> B[Domain: Wallet]
  B --> C[Module: Accounts]
  B --> D[Module: Transfers]
  C --> E[Spec: non-negative balance]
  C --> F[Spec: withdraw]
  D --> G[Spec: conserve total]
  D --> H[Spec: transfer]
  E -. constrains .-> H
  F -. implemented by .-> J[wallet.withdraw]
  H -. implemented by .-> K[wallet.transfer]
  G -. formalized by .-> L[Wallet.transfer_conserves]
  H -. formalized by .-> M[Wallet.transfer]
  H -. verified by .-> N[Transfer tests]
```

Le etichette del diagramma leggibile possono essere inverse rispetto alla direzione di storage specificata nella tabella; il renderer deve esplicitare la semantica per evitare ambiguità.

### 7.3 Query e impatto

Il grafo deve permettere di ottenere antenati, discendenti, dipendenze dirette, dipendenze transitive, archi inversi, modelli Lean collegati, teoremi, test, istruzioni applicabili e policy effettive. L'impact analysis deve identificare le evidenze da invalidare quando cambiano spec, modello, teorema, implementazione, test, dipendenza o configurazione rilevante.

Esempio:

```bash
spec impact --symbol wallet.transfer --depth 3
spec impact --spec S042 --include-formal --include-tests
```

```json
{
  "root": "S042",
  "direct": ["B042", "L042", "P042", "T042"],
  "transitive": ["S051"],
  "protected": ["S042", "S051"],
  "invalidated_evidence": ["E093", "E094"],
  "unknown_dependencies": [],
  "truncated": false
}
```

L'impatto previsto non coincide con una prova che ogni nodo debba essere modificato. La CLI deve distinguere tra entità da verificare, entità sicuramente cambiate e entità potenzialmente coinvolte. Se un limite di profondità tronca l'esplorazione, deve dichiararlo.

---

<a id="8-binding-al-codice-e-fingerprint"></a>
## 8. Binding al codice e fingerprint

### 8.1 Scopo

[R] Una specifica foglia deve poter essere vincolata a una precisa entità sorgente, così che una modifica sia rilevata e possa richiedere nuove verifiche. L'identità del simbolo, il contenuto osservato e l'evidenza di aderenza sono concetti distinti.

Il binding candidato descrive a quale simbolo si intende collegare una spec. L'evidenza verificata descrive quali revisioni sono state sottoposte ai controlli richiesti. Un hash non dimostra l'equivalenza semantica del codice alla specifica. Nemmeno un AST hash identico garantisce comportamento identico in un contesto diverso.

### 8.2 Identificazione dei simboli

[P] L'adapter di linguaggio risolve un simbolo usando percorso relativo alla root, nome qualificato, kind e, se necessario, discriminatori per overload o definizioni multiple. Per Python: `ast` come base, LibCST come candidato per estrazione precisa, metadati di scope e risoluzione dei nomi. Non utilizzare `import` dei moduli come meccanismo primario di scoperta, poiché può eseguire codice con effetti collaterali.

```json
{
  "id": "B042",
  "spec": "S042",
  "target": {
    "language": "python",
    "path": "src/wallet/transfer.py",
    "qualified_name": "wallet.transfer.transfer",
    "kind": "function"
  },
  "coverage": "direct",
  "dependency_mode": "conservative"
}
```

Il binding deve rilevare simbolo assente, rinominato, duplicato, non risolvibile o spostato. Per un rename può proporre candidati, ma non deve ricollegare automaticamente una spec a un simbolo ambiguo. L'ID stabile del binding non è il nome della funzione.

### 8.3 Fingerprint distinti

| Fingerprint | Finalità |
|---|---|
| `source_hash` | Rilevare modifiche ai byte del sorgente osservato |
| `ast_hash` | Rilevare modifiche sintattiche strutturali ignorando metadati non rilevanti |
| `signature_hash` | Rilevare modifiche di firma, tipi, default, decoratori rilevanti |
| `spec_hash` | Identificare il contenuto semantico della specifica |
| `model_hash` | Identificare definizioni Lean e dipendenze rilevanti |
| `theorem_statement_hash` | Identificare enunciati e tipi delle proprietà richieste |
| `proof_hash` | Identificare il materiale di prova rilevante |
| `test_hash` | Identificare test, fixture e configurazione pertinenti |
| `dependency_hash` | Identificare dipendenze osservabili e dichiarate |
| `environment_hash` | Identificare toolchain, adapter, configurazione e dipendenze versionate |
| `policy_hash` | Identificare la politica di verifica quando incide sul risultato |

Non tutti gli hash devono essere implementati separatamente nell'MVP. La separazione concettuale consente in seguito invalidazioni più precise. Per Lean, l'estrazione affidabile delle singole dichiarazioni e delle dipendenze transitive è una decisione tecnica da validare; inizialmente è preferibile un hash conservativo dei file e del progetto formale.

### 8.4 AST hash: esempio minimale

```python
import ast
import hashlib
import textwrap


def ast_fingerprint(source: str) -> str:
    tree = ast.parse(textwrap.dedent(source))
    normalized = ast.dump(tree, include_attributes=False)
    payload = ("python-ast-v1\0" + normalized).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
```

L'esempio assume che il sorgente della funzione sia già estratto correttamente. Cambiamenti di spaziatura che lasciano invariato l'AST producono lo stesso hash. Un docstring, una stringa letterale, un decoratore o un default possono invece cambiarlo e possono avere effetti osservabili. Non rimuovere indiscriminatamente elementi dall'AST per ridurre invalidazioni. La normalizzazione deve essere versionata e legata alla versione di Python quando la rappresentazione può cambiare.

### 8.5 Dipendenze indirette e fingerprint compositi

```python
TAX_RATE = 22


def calculate_tax(amount: int) -> int:
    return amount * TAX_RATE // 100


def calculate_total(amount: int) -> int:
    return amount + calculate_tax(amount)
```

Cambiare `TAX_RATE` non cambia l'AST di `calculate_total`, ma ne può cambiare l'output. Serve un fingerprint di verifica che incorpori dipendenze, non soltanto l'AST della funzione.

Per dipendenze acicliche, si può adottare uno schema ispirato ai Merkle DAG:

```text
H(entity) = hash(
    algorithm_version,
    semantic_hash(entity),
    sorted(dependency_id, H(dependency))
)
```

In presenza di cicli, raggruppare le componenti fortemente connesse e calcolare l'hash del grafo condensato, includendo il contenuto e le relazioni interne del gruppo. Non applicare ingenuamente una ricorsione di hash a un grafo ciclico.

Python è dinamico: globali, decoratori, dispatch, alias, import condizionali, monkey patching, file di configurazione e dipendenze esterne possono rendere incompleta l'analisi. [P] L'MVP può invalidare conservativamente a livello di modulo o progetto, consentire dipendenze dichiarate e riportare `dependency_coverage: partial` quando non conosce tutte le dipendenze. Non vendere la precisione dell'hash come completezza semantica.

### 8.6 Lockfile e stato candidato

[P] Il verificatore registra un file `.spec/spec.lock` o equivalente, contenente l'ultima configurazione che ha superato i controlli richiesti. Il lockfile è un dato derivato, non la fonte autorevole del comportamento.

```json
{
  "schema_version": 1,
  "fingerprint_algorithm": "sha256-v1",
  "verified_run": "R018",
  "entries": {
    "B042": {
      "spec_hash": "7e9f...",
      "symbol_hash": "a81c...",
      "dependency_hash": "f129...",
      "model_hash": "45ac...",
      "theorem_statement_hash": "e17c...",
      "proof_hash": "6b04...",
      "test_hash": "8b20...",
      "environment_hash": "0fa3...",
      "policy_hash": "e72a...",
      "evidence": ["E093", "E094"]
    }
  }
}
```

Un binding nuovo o modificato è un candidato da verificare. L'agente può aggiornare i riferimenti a entità del codice, ma il compilatore deve rigenerare i fingerprint osservati, non accettare come prova il valore scritto manualmente dall'agente. Il lockfile può essere manipolato come qualsiasi file locale: non è una firma crittografica di un'autorità indipendente. In CI le evidenze devono poter essere ricontrollate dalle sorgenti, evitando di considerare un file modificato come garanzia.

### 8.7 Regole di invalidazione e avanzamento

| Modifica | Azione minima |
|---|---|
| Specifica | Invalidare evidenze dipendenti e segnalare riesame di modello e codice |
| Definizione Lean | Ricompilare Lean, riesaminare comportamento e conformità |
| Enunciato del teorema | Ricontrollare proprietà richieste, governance e conformità dove rilevante |
| Corpo della prova | Ricontrollare la prova e dipendenze; evitare di assumere che sia invariato senza confronto affidabile |
| Simbolo sorgente | Ricontrollare binding, dipendenze, conformità e test |
| Dipendenza nota | Propagare l'invalidazione ai dipendenti |
| Test o fixture | Invalidare evidenze empiriche interessate |
| Ambiente o policy di verifica | Rieseguire i controlli non più comparabili |

**Distinzione essenziale:** uno stato `stale` è una condizione iniziale di invalidazione, non un errore che rende impossibile il ritorno allo stato valido. Il normale `spec run` deve poter verificare i candidati nuovi o cambiati, e, se tutti i controlli obbligatori del perimetro passano e lo snapshot è invariato, aggiornare il lockfile atomicamente. Una modalità opzionale `--check-locked` può richiedere una revisione già registrata e segnalare un lockfile non aggiornato. Non richiedere all'agente di modificare manualmente gli hash per risolvere la compilazione.

Se un cambiamento è rilevato ma non è previsto alcun controllo di conformità significativo, il compilatore deve indicare l'assenza di evidenza; non può trasformare un semplice rebind in una prova di aderenza.

---
<a id="9-lean-4-e-formalizzazione"></a>
## 9. Lean 4 e formalizzazione

### 9.1 Ruolo definitivo di Lean

[R] L'agente scrive le specifiche strutturate e il corrispondente Lean direttamente, come parte della stessa attività progettuale. Il successivo sviluppo del codice applicativo si basa su entrambe le rappresentazioni. Non è previsto un transpiler automatico, né una conversione obbligatoria dall'AST del codice a Lean.

La specifica conserva l'intenzione, i vincoli, il contesto, le decisioni e gli aspetti non formalizzati. Lean esprime la logica matematica, il comportamento di riferimento e le proprietà dimostrabili. Il codice realizza il comportamento nel contesto applicativo reale. I tre artefatti rimangono distinti e collegati.

```mermaid
flowchart TD
  U[Intenzione dell'utente] --> A[Agente: progettazione]
  A --> S[Specifiche strutturate]
  A --> L[Definizioni e teoremi Lean]
  S <--> L
  S --> B[Agente: scrittura dei test e del codice]
  L --> B
  B --> C[Codice applicativo]
  B --> T[Test]
  L --> V[Spec run]
  S --> V
  C --> V
  T --> V
  V --> D[Diagnostica ed evidenze]
  D --> B
```

«Contemporaneamente» indica co-progettazione e sincronizzazione concettuale, non necessariamente scrittura nello stesso comando o nella stessa fase. Il workflow può chiedere prima le spec, poi Lean, quindi un riesame reciproco. L'implementazione applicativa deve poter partire da un quadro coerente, secondo le condizioni previste dal workflow.

### 9.2 Livello di astrazione

[R] Mantenere Lean il meno astratto possibile, finché ragionevole. La misura della qualità non è il numero di dettagli copiati dal codice, ma quanto il modello rappresenta il comportamento necessario affinché un agente possa implementare la funzionalità senza reinventare la logica.

| Livello | Descrizione | Valutazione |
|---|---|---|
| 1 — Proprietà isolate | Teoremi su espressioni o predicati matematici | Utili come lemmi, spesso insufficienti come unica descrizione |
| 2 — Funzione di riferimento | Input, output, errori, trasformazioni e proprietà | Livello preferito per logica pura |
| 3 — Modello di dominio | Entità, stati, transizioni e invarianti globali | Preferito per regole che attraversano più funzioni |
| 4 — Modello infrastrutturale | Database, concorrenza, rete, IO, guasti e rollback | Solo quando tali aspetti sono critici e il costo è giustificato |

La scelta tra i livelli non è una gerarchia di validità. Un modello più astratto può essere la scelta giusta per una proprietà globale; un modello più concreto può essere utile come oracolo senza necessariamente descrivere tutti i dettagli dell'infrastruttura.

### 9.3 Ambiti favorevoli

Formalizzare prioritariamente funzioni pure, algoritmi, aritmetica esatta, regole di business, autorizzazioni, macchine a stati, transizioni di stato, strutture dati e invarianti che coinvolgono più entità. Formalizzare con cautela mutabilità, identità degli oggetti, concorrenza, filesystem, networking, floating point, temporizzazione e comportamenti dipendenti da librerie esterne.

Una specifica foglia deve poter esistere anche senza Lean quando non è ragionevole formalizzarla. Viceversa un unico modello Lean può coprire più spec e simboli. La configurazione può rendere obbligatorie particolari proprietà per domini ad alta criticità.

### 9.4 Esempio: autorizzazione

Specifica: un amministratore attivo può leggere qualsiasi risorsa, un utente attivo può leggere le proprie risorse e un utente disattivato non può leggere alcuna risorsa, indipendentemente dal ruolo.

```lean
namespace Auth

def canRead (active admin owner : Bool) : Bool :=
  active && (admin || owner)

theorem inactive_denied (admin owner : Bool) :
    canRead false admin owner = false := by
  rfl

theorem active_admin_allowed (owner : Bool) :
    canRead true true owner = true := by
  rfl

theorem active_owner_allowed (admin : Bool) :
    canRead true admin true = true := by
  cases admin <;> rfl

theorem unrelated_user_denied :
    canRead true false false = false := by
  rfl

end Auth
```

L'agente potrebbe inizialmente scrivere `(active && owner) || admin`. Il teorema `inactive_denied` non sarebbe vero per `admin = true`, segnalando un problema già nella progettazione. Non si può riparare tale errore semplicemente scegliendo un'altra tattica di prova: occorre correggere la definizione o riesaminare il requisito con l'utente se protetto.

Implementazione indipendente, scritta dall'agente dopo avere consultato spec e Lean:

```python
def can_read(active: bool, admin: bool, owner: bool) -> bool:
    return active and (admin or owner)
```

L'enunciato dei teoremi è rilevante quanto la definizione. Dimostrare soltanto che un amministratore attivo è autorizzato non garantisce il divieto per utenti disattivati.

### 9.5 Esempio: trasferimento con risultato esplicito

Si usano interi esatti per rappresentare unità monetarie minime. Per rendere il comportamento confrontabile, distinguere successo, input invalido e fondi insufficienti.

```lean
import Mathlib

namespace Wallet

inductive TransferError where
  | invalidInput
  | insufficientFunds
  deriving Repr, DecidableEq

def transfer (src dst amount : Int) : Except TransferError (Int × Int) :=
  if src < 0 ∨ dst < 0 ∨ amount < 0 then
    .error .invalidInput
  else if amount > src then
    .error .insufficientFunds
  else
    .ok (src - amount, dst + amount)

theorem successful_transfer_preserves_total
    (src dst amount newSrc newDst : Int)
    (h : transfer src dst amount = .ok (newSrc, newDst)) :
    newSrc + newDst = src + dst := by
  unfold transfer at h
  split at h
  · simp at h
  · split at h
    · simp at h
    · simp at h
      obtain ⟨hSrc, hDst⟩ := h
      omega

end Wallet
```

Questo esempio illustra l'obiettivo della prova: non dimostrare soltanto l'identità aritmetica `(src - amount) + (dst + amount) = src + dst`, ma legare la proprietà al risultato effettivo della funzione `transfer`. La sintassi della prova sopra deve essere validata sulla toolchain Lean/Mathlib scelta; non costituisce un artefatto compilato.

Aggiungere proprietà obbligatorie relative a non negatività dei saldi in caso di successo, rifiuto di importi negativi, rifiuto dei fondi insufficienti, assenza di alterazione dello stato in caso di errore quando il modello rappresenta lo stato e comportamento atteso per importo zero. La gestione dei trasferimenti allo stesso conto richiede identità dei conti, assente da questo piccolo modello: deve essere specificata separatamente a livello di dominio o adapter.

### 9.6 Limiti semantici da rispettare

Non si traduce automaticamente Python in Lean, ma le differenze tra linguaggi rimangono rilevanti quando il modello rappresenta la semantica desiderata.

| Differenza | Rischio | Regola progettuale |
|---|---|---|
| `Nat` vs `Int` | Sottrazione di naturali troncata a zero | Scegliere tipi coerenti con il dominio e verificare il mapping |
| Divisione e modulo | Convenzioni diverse per numeri negativi o divisore zero | Esplicitare arrotondamento, resto ed errori |
| Numeri razionali vs float | Una prova esatta non garantisce comportamento floating point | Usare rappresentazione esatta oppure formalizzare tolleranze e semantica numerica |
| Eccezioni vs `Option` / `Except` | Perdita di categorie di errore o di informazioni | Definire mapping esplicito degli errori osservabili |
| Type hints Python | Annotazioni non necessariamente applicate a runtime | Dichiarare dominio degli input e validarli dove necessario |
| Mutabilità e aliasing | Due riferimenti condivisi non equivalgono a due valori immutabili | Modellare lo stato esplicitamente se influenza il contratto |
| Terminazione | Python può eseguire un ciclo non terminante | Esplicitare limiti, terminazione o computazione parziale dove rilevante |
| IO e dipendenze esterne | Modello puro ignora guasti e concorrenza | Formalizzare gli effetti critici o verificarli con test di integrazione |

Esempi da tenere a mente durante la progettazione:

```text
Python: 3 - 5 = -2; Lean Nat: 3 - 5 = 0.
Python: 5 // -2 = -3; la divisione Int predefinita di Lean usa una diversa convenzione.
Python float: 0.1 + 0.2 == 0.3 è falso; nei razionali esatti la corrispondente uguaglianza è vera.
```

Una prova su una rappresentazione astratta deve riportare le sue assunzioni, soprattutto quando l'implementazione usa un'altra semantica.

### 9.7 Functional core, imperative shell

[P] Quando utile, incoraggiare l'agente a isolare la logica pura dal codice di integrazione: il core riceve valori, calcola transizioni e restituisce risultati; la shell gestisce database, IO, autenticazione, serializzazione, concorrenza e log. Lean modella prevalentemente il core. I test di integrazione verificano che la shell applichi correttamente le transizioni e rispetti le condizioni esterne necessarie.

Questo pattern non è un vincolo universale sull'architettura dei progetti. Serve a ridurre l'astrazione necessaria e il costo della formalizzazione, senza fingere che la prova del core garantisca atomicità delle transazioni o correttezza del database.

### 9.8 Riferimenti formali e artefatti

```json
{
  "id": "L042",
  "kind": "formal_model",
  "module": "Wallet.Transfer",
  "path": "formal/Wallet/Transfer.lean",
  "definition": "Wallet.transfer",
  "spec_refs": ["S042"],
  "scope": "pure_state_transition",
  "assumptions": ["exact integers", "distinct account IDs checked externally"],
  "required_theorems": ["P042", "P043"],
  "executable": true
}
```

```json
{
  "id": "P042",
  "kind": "theorem",
  "name": "Wallet.successful_transfer_preserves_total",
  "model_ref": "L042",
  "spec_refs": ["S042", "S051"],
  "required": true,
  "property": "Successful transfer preserves total balance"
}
```

Il sistema deve verificare l'esistenza di moduli e dichiarazioni richieste, non solo il successo generico della build. Un teorema rinominato, assente o sostituito da una dichiarazione non corrispondente deve produrre diagnostica. La CLI deve poter recuperare definizioni Lean e enunciati senza restituire di default l'intero corpo delle prove; in fase di formalizzazione e debugging deve poter fornire anche prove e lemmi pertinenti.

### 9.9 Politica di verifica Lean

- Usare una toolchain Lean 4 e un progetto Lake con versioni dichiarate; Mathlib è una dipendenza opzionale secondo i modelli.
- Eseguire la build appropriata e raccogliere errori e warning con riferimenti a file, posizione e dichiarazione, quando disponibili.
- Verificare che ogni proprietà richiesta risulti presente e controllata dal kernel nel progetto compilato.
- Controllare le assunzioni e gli assiomi da cui dipendono i teoremi richiesti. Rifiutare `sorryAx` e assiomi non autorizzati nella politica di verifica applicabile. Una allowlist deve distinguere gli assiomi logici ammessi da ipotesi o scorciatoie non accettate.
- Evitare controlli basati soltanto su ricerca testuale di `sorry`: un teorema può dipendere transitivamente da una prova incompleta. `#print axioms` è un possibile strumento iniziale; un adapter più strutturato può interrogare l'ambiente Lean.
- Conservare versione del toolchain, dipendenze formali, enunciati e fingerprint delle prove nel record di verifica.
- Distinguere una prova incompleta o fallita da una dimostrazione non richiesta. Non presentare una proprietà assente come dimostrata.
- Trattare cambiamenti agli enunciati o al comportamento del modello come possibili cambiamenti semantici, da segnalare secondo la governance delle spec associate.

### 9.10 Validità logica, verità vacua e completezza

Un teorema valido non implica che sia utile, che corrisponda al requisito o che copra ogni comportamento desiderato. Per esempio, da ipotesi contraddittorie `amount > balance` e `amount ≤ balance` si può dimostrare una conclusione arbitraria. Un invariante provato su un modello che rifiuta sempre ogni input potrebbe essere soddisfatto in modo vacuo.

[P] Per le proprietà critiche chiedere anche teoremi di comportamento positivo (es. esistenza o successo per input validi), casi di errore, esempi testabili e, quando possibile, evidenze di soddisfacibilità delle precondizioni. La verifica generale di coerenza di tutte le specifiche in linguaggio naturale o l'identificazione universale di teoremi inutili non è automatizzabile. Usare diagnostica distinta per rischio, review o controllo effettivamente fallito.

### 9.11 Modalità senza Lean e formalizzazione progressiva

| Modalità proposta | Descrizione |
|---|---|
| `none` | Spec senza formalizzazione, motivata o consentita dalla policy |
| `model` | Modello Lean presente, con build verificata, senza proprietà obbligatorie dimostrate |
| `proved_model` | Modello e insieme esplicito di proprietà richieste verificati |
| `executable_reference` | Modello eseguibile impiegato anche per test di conformità |
| `refinement` | Eventuale prova di corrispondenza tra implementazione e modello, solo se disponibile |

Queste modalità descrivono capacità, non un singolo ordinamento assoluto delle garanzie. Un modello eseguibile può avere o non avere teoremi; le evidenze vanno registrate separatamente. L'MVP può supportare `none`, `model` e proprietà richieste, aggiungendo un harness di confronto per modelli eseguibili.

---

<a id="10-conformita-tra-modello-e-implementazione"></a>
## 10. Conformità tra modello e implementazione

### 10.1 Problema centrale

Supponiamo che un modello Lean `M` soddisfi una proprietà `P` per tutti gli input del suo dominio. Per trasferire quella garanzia al codice `C` servirebbe un'appropriata relazione di corrispondenza fra i due comportamenti, oltre alle assunzioni sulle rappresentazioni e l'ambiente.

```text
ProofValid(M, P)  non implica  P(C)
BindingCurrent(S, C)  non implica  C conforms to S
TestsPass(C, T)  non implica  assenza universale di bug
```

Il compilatore deve mantenere distinti i tre risultati. L'aderenza al testo naturale della spec rimane in parte una responsabilità di progettazione e review; anche un modello formalmente corretto può formalizzare un intento sbagliato.

### 10.2 Tecniche di verifica supportabili

| Tecnica | Modalità | Garanzia e limiti |
|---|---|---|
| Test applicativi | Unit, integration, end-to-end | Evidenza sui casi eseguiti |
| Contratti runtime | Check di input, output, invarianti | Evidenza sulle esecuzioni osservate |
| Test property-based | Input generati e proprietà | Esplorazione empirica; nessuna prova generale |
| Differential testing | Stesso input al codice e al modello Lean | Evidenza di equivalenza sui casi confrontati |
| Enumerazione esaustiva | Dominio finito e interamente enumerabile | Equivalenza sul dominio dichiarato, assumendo harness e mapping corretti |
| Verifica formale dell'implementazione | Prova di refinement o semantica del linguaggio | Garanzia più forte entro le ipotesi; non prevista come requisito MVP |

[P] L'integrazione iniziale può usare adapter di test scritti dall'agente. Non occorre tradurre il sorgente: basta un ponte dati che chiami la funzione applicativa e il riferimento Lean. La presenza di un modello Lean eseguibile non obbliga l'applicazione di produzione a eseguire Lean a runtime.

### 10.3 Harness di confronto

Un harness dovrebbe dichiarare il mapping degli input e degli output, il dominio testato, come rappresentare errori e stati, il modello di riferimento e il simbolo applicativo, eventuali limiti di esecuzione e le modalità di generazione dei casi.

```json
{
  "id": "T042",
  "kind": "conformance_test",
  "spec_ref": "S042",
  "model_ref": "L042",
  "binding_ref": "B042",
  "method": "differential",
  "runner": "pytest",
  "selector": "tests/conformance/test_transfer.py",
  "input_domain": "integers encoded as decimal strings",
  "output_mapping": "tagged result with error code or tuple",
  "required": true
}
```

Per l'esempio di autorizzazione, il dominio è formato da 8 combinazioni booleane. Si può enumerare l'intero dominio invece di campionare. Per interi, liste e stati complessi, usare test di confine, casi specifici e property-based testing. Il runner dovrebbe conservare un eventuale controesempio minimizzato e i dati necessari per riprodurlo, evitando di registrare segreti o input di produzione non autorizzati.

[P] Un piccolo eseguibile Lean o wrapper dedicato può ricevere input strutturati e produrre output strutturati. Per evitare il costo di avvio di un processo per ogni caso, supportare batch di input. La modalità IPC/FFI più efficiente può essere valutata in seguito. Il wrapper non è un transpiler: è un adapter di esecuzione e serializzazione.

### 10.4 Stati e precisione delle garanzie

```json
{
  "spec": "S042",
  "binding": "current",
  "formal": {
    "build": "passed",
    "required_proofs": "passed",
    "axiom_policy": "passed"
  },
  "conformance": {
    "method": "differential",
    "status": "passed",
    "cases": 1000,
    "domain_exhaustive": false
  },
  "implementation_proven": false,
  "application_tests": "passed"
}
```

Ogni dimensione deve avere uno stato indipendente: `passed`, `failed`, `not_required`, `not_configured`, `blocked`, `stale`, `error` o altra variante documentata. `not_configured` non equivale a `passed`; se il controllo è richiesto, l'assenza di configurazione deve impedire il successo finale del perimetro di verifica.

---

<a id="11-compilatore-delle-specifiche"></a>
## 11. Compilatore delle specifiche

### 11.1 Comando centrale

[R] `spec run` è il comando principale di compilazione e verifica. Ogni invocazione deve tentare di eseguire sempre la suite di test applicativa configurata, anche se la validazione della IR, il binding o Lean rilevano problemi. Non deve esistere un'opzione di `spec run` che salti tali test. Comandi diagnostici separati per ispezionare Lean o la IR possono essere previsti, senza sostituire la verifica complessiva.

Se l'ambiente è assente, il processo non si avvia, viene interrotto o va in timeout, il risultato dei test deve essere `error`, `blocked` o `cancelled`, con motivazione, non `passed`. «Sempre» significa nessuna scorciatoia deliberata nella pipeline; non si può garantire il completamento in caso di guasto esterno.

### 11.2 Pipeline

1. Risolvere progetto, configurazione, policy di verifica, identificativo run e snapshot iniziale.
2. Pianificare e avviare i test applicativi indipendentemente dalla validazione delle spec.
3. Validare schema, ID, riferimenti, integrità e gerarchia del grafo.
4. Risolvere entità del codice e copertura applicabile.
5. Calcolare fingerprint e confrontare con l'ultima evidenza verificata.
6. Determinare invalidazioni dirette e transitive e raccogliere warning di governance.
7. Verificare progetto Lean, proprietà obbligatorie, riferimenti e assiomi.
8. Eseguire controlli di conformità applicabili, rispettando le dipendenze necessarie.
9. Aggregare diagnostica e risultati di tutte le verifiche, comprese quelle non eseguibili.
10. Verificare che gli input osservati non siano cambiati durante il run.
11. Registrare lo storico e, soltanto dopo esito positivo dei controlli richiesti, aggiornare le evidenze correnti e il lockfile.
12. Restituire output machine-first ed exit code coerente.

```mermaid
flowchart TD
  R[spec run] --> S[Snapshot e piano controlli]
  S --> A[IR / graph / coverage / binding]
  S --> B[Lean build e proof checker]
  S --> C[Suite di test applicativa: sempre]
  A --> D[Conformità applicabile]
  B --> D
  A --> E[Aggregatore]
  B --> E
  C --> E
  D --> E
  E --> F{Controlli obbligatori passati?}
  F -->|No| G[Storico e diagnostica; nessun nuovo lock verificato]
  F -->|Sì| H{Snapshot invariato?}
  H -->|No| G
  H -->|Sì| I[Registra evidenze e lockfile atomicamente]
```

Non applicare un fail-fast globale. I controlli dipendenti da informazioni mancanti devono essere marcati `blocked`; quelli indipendenti continuano. Un fallimento della suite applicativa non rende inutile raccogliere i risultati di Lean, e viceversa. La parallelizzazione è consentita soltanto se i runner non interferiscono tra loro o con lo snapshot. Se necessario, serializzarli mantenendo la raccolta completa della diagnostica.

### 11.3 Validità strutturale e logica

Il compilatore deve distinguere: well-formedness della IR, integrità referenziale, validità delle prove, soddisfazione della politica di copertura, conformità osservata e freschezza delle evidenze. Non può decidere automaticamente tutte le contraddizioni semantiche di specifiche in linguaggio naturale.

Una revisione è accettata dalla pipeline quando tutti i controlli richiesti dalla policy applicabile sono passati, nessun controllo richiesto è mancante o bloccato e la revisione osservata è coerente. I warning di governance non influiscono da soli sull'exit code. L'accettazione significa «controlli configurati superati», non «software matematicamente corretto in ogni possibile esecuzione».

### 11.4 Diagnostica tipizzata

[P] La diagnostica primaria deve essere JSON compatto, con codici stabili e informazioni specifiche sufficienti a guidare l'agente. Il testo umano è supplementare. Ogni errore contiene almeno `code`, `severity`, `entity_refs`, `message` o `reason`, eventuale posizione, dati di confronto, dipendenze interessate e azione suggerita quando disponibile.

| Codice proposto | Condizione |
|---|---|
| `E101` | `INVALID_SCHEMA` |
| `E102` | `UNRESOLVED_REFERENCE` |
| `E103` | `INVALID_HIERARCHY` |
| `E104` | `REVISION_CONFLICT` |
| `E204` | `MISSING_BINDING` |
| `E205` | `SYMBOL_NOT_FOUND` |
| `E206` | `AMBIGUOUS_SYMBOL` |
| `E301` | `LEAN_BUILD_FAILED` |
| `E302` | `REQUIRED_PROOF_MISSING_OR_INCOMPLETE` |
| `E303` | `UNAUTHORIZED_AXIOM` |
| `E304` | `REQUIRED_DECLARATION_NOT_FOUND` |
| `E401` | `APPLICATION_TEST_FAILED` |
| `E402` | `PRECONDITION_VIOLATED` |
| `E403` | `POSTCONDITION_VIOLATED` |
| `E404` | `INVARIANT_VIOLATED` |
| `E405` | `MODEL_CODE_MISMATCH` |
| `E501` | `REQUIRED_SPEC_COVERAGE_MISSING` |
| `E701` | `REQUIRED_CHECK_NOT_CONFIGURED` |
| `E702` | `SNAPSHOT_CHANGED_DURING_RUN` |
| `E703` | `RUNNER_ERROR_OR_TIMEOUT` |
| `W201` | `SPEC_CHANGED_SINCE_VERIFIED_RUN` |
| `W202` | `SYMBOL_CHANGED_SINCE_VERIFIED_RUN` |
| `W203` | `DEPENDENCY_CHANGED_OR_UNCERTAIN` |
| `W601` | `PROTECTED_SPEC_MODIFIED` |
| `W602` | `PROTECTED_FORMAL_ARTIFACT_MODIFIED` |
| `W603` | `GOVERNANCE_POLICY_RELAXED` |
| `W604` | `INSTRUCTION_CONFLICT` |

Le revisioni cambiate non sono automaticamente errori bloccanti nella normale compilazione: devono essere verificate. In modalità `--check-locked`, uno stato stale può invece essere un errore per la specifica semantica del comando.

### 11.5 Esempio di risultato fallito

```json
{
  "schema_version": 1,
  "run": "R019",
  "ok": false,
  "snapshot": "a31c...",
  "checks": {
    "structure": "passed",
    "bindings": "passed",
    "lean_build": "passed",
    "required_proofs": "passed",
    "axiom_policy": "passed",
    "conformance": "failed",
    "application_tests": "failed"
  },
  "diagnostics": [
    {
      "code": "E405",
      "severity": "error",
      "spec": "S042",
      "symbol": "auth.can_read",
      "reason": "MODEL_CODE_MISMATCH",
      "input": [false, true, false],
      "expected": false,
      "actual": true
    }
  ],
  "test_summary": {"passed": 83, "failed": 1, "skipped": 0},
  "invalidated": ["S042"],
  "lock_updated": false
}
```

### 11.6 Politica exit code (proposta)

| Codice | Significato |
|---|---|
| `0` | Operazione riuscita; warning eventualmente presenti |
| `1` | Uno o più controlli richiesti non sono passati |
| `2` | Argomenti o configurazione non validi |
| `3` | Errore di infrastruttura o operazione non completabile |

Documentare eventuali codici ulteriori, precedenza fra errori multipli e comportamento in caso di interruzione. Gli agenti devono poter discriminare un fallimento logico da un errore nell'ambiente. Quando è impossibile produrre un risultato completo, non emettere un JSON parziale spacciandolo per run riuscito.

---

<a id="12-esecuzione-dei-test-e-gestione-delle-evidenze"></a>
## 12. Esecuzione dei test e gestione delle evidenze

### 12.1 Test runner applicativo

[R] Ogni `spec run` esegue la suite configurata. Per un progetto Python l'adapter predefinito può usare pytest, ma il core deve consentire un comando configurabile per altri linguaggi. Il comando è definito esplicitamente dal progetto, con directory di lavoro, timeout, variabili di ambiente consentite ed eventuale parser dei risultati.

```json
{
  "testing": {
    "command": ["python", "-m", "pytest"],
    "cwd": ".",
    "timeout_seconds": 600,
    "runner": "pytest",
    "require_nonempty_suite": true
  }
}
```

Preferire array di argomenti ed esecuzione senza shell, salvo configurazione esplicita e consapevole. Non inferire il successo solo dalla presenza di stringhe come `passed` nell'output. Rispettare exit code del runner, contatori, timeout, errori di raccolta, test saltati e policy sul numero minimo di test. Non trattare una suite vuota come successo se sono richiesti test.

### 12.2 Politica incrementale

[P] Lean e analisi statiche possono usare caching basato su input e dipendenze; l'impact analysis permette di riutilizzare evidenze non invalidate. I test applicativi, per requisito espresso, non devono essere sostituiti da risultati cached in `spec run`. Un'eventuale opzione di analisi rapida, priva della suite completa, deve avere un nome distinto, per esempio `spec inspect`, e non aggiornare il lockfile come se fosse avvenuta una compilazione completa.

### 12.3 Evidence store

Ogni risultato di verifica registra almeno run ID, tipo di controllo, stato, target, fingerprint di input, configurazione/toolchain, timestamp, durata e diagnostica rilevante. Le prove Lean devono includere i riferimenti alle proprietà controllate e l'esito della politica sugli assiomi. Le evidenze empiriche indicano metodo, numero di casi, eventuale esaustività del dominio, seed se applicabile e controesempi riproducibili.

Dati distinti:

- **Current state:** fingerprint calcolato sul workspace attuale.
- **Last run:** esito dell'ultima esecuzione, anche fallita.
- **Last verified state:** ultima revisione per cui i controlli richiesti sono riusciti.
- **History:** risultati storici, utili per dashboard, debugging e benchmark.

Un run fallito non deve cancellare l'ultima evidenza riuscita, ma deve rendere chiaro che non si applica al nuovo snapshot se questo è cambiato. Una run riuscita non deve sovrascrivere silenziosamente la storia delle run precedenti.

### 12.4 Snapshot e CI

[P] Un risultato deve riferirsi al medesimo snapshot per codice, spec, Lean, test e configurazione. Il compilatore può eseguire in un ambiente isolato o rilevare mutazioni prima e dopo l'esecuzione; un semplice confronto finale non rileva ogni modifica temporanea intermedia. Per garanzie più forti, usare snapshot immutabili/worktree isolati e runner controllati. Per l'MVP, almeno rilevare divergenze finali e non aggiornare il lockfile quando sono presenti.

In CI eseguire `spec run` sul commit effettivo da verificare, controllare che le versioni dichiarate dei tool siano rispettate e conservare l'output strutturato come artefatto. Un lockfile versionato può aiutare il review, ma non deve sostituire la riesecuzione dei controlli obbligatori. La modifica di policy, test o teoremi è visibile nel diff, non automaticamente bloccata dalla governance.

---
<a id="13-governance-dichiarativa"></a>
## 13. Governance dichiarativa

### 13.1 Obiettivo e significato

[R] L'utente deve poter distinguere specifiche modificabili autonomamente e specifiche modificabili soltanto dopo aver chiesto la sua autorizzazione. L'autorizzazione è un flag semantico destinato all'agente, non una credenziale gestita dalla libreria. La libreria non deve controllare se l'utente abbia realmente autorizzato una modifica.

Il messaggio atteso dall'agente può essere: «La specifica S042 stabilisce un comportamento che normalmente non dovrei modificare. Per realizzare la richiesta sarebbe necessario cambiarlo in questo modo. Vuoi autorizzare la modifica?». La domanda deve precedere la scrittura, non limitarsi a notificare una modifica già effettuata.

| Policy | Condotta dell'agente | Comportamento della libreria |
|---|---|---|
| `mutable` | Modifica autonoma se coerente con il task e le altre regole | Operazione ordinaria |
| `approval_required` | Chiedere prima; procedere solo dopo il consenso dell'utente | Esporre policy e warning non bloccanti |
| `inherit` | Applicare la politica effettiva del contesto gerarchico | Risolvere l'ereditarietà |
| `immutable` [P] | Non modificare nell'ambito del normale task; richiedere revisione esplicita del vincolo | Eventuale warning più forte, comunque non bloccante |

I primi due livelli costituiscono il requisito espresso. `inherit` è un meccanismo di risoluzione e non un terzo grado di autorità. `immutable` è una possibile estensione, non necessaria al primo rilascio; non deve mai essere presentato come immutabilità tecnica.

### 13.2 Ereditarietà e modifica della policy

La gerarchia deve poter associare una policy a un dominio, modulo, specifica aggregata o foglia. La query restituisce sempre policy dichiarata, policy effettiva, fonte e motivazione, così che l'agente non debba ricostruire gli antenati da solo.

```json
{
  "id": "S042",
  "policy": {"declared": "inherit", "effective": "approval_required", "source": "S010", "reason": "Stable business contract"}
}
```

[P] Default configurabile a livello di progetto. Per l'MVP può essere `mutable`, con scelta esplicita all'inizializzazione. Un genitore protetto dovrebbe trasmettere il vincolo ai discendenti, salvo override esplicito considerato sensibile. La definizione esatta di precedenza e override è una decisione aperta: la variante più prudente è applicare il vincolo più restrittivo lungo il percorso, con eccezioni dichiarate dall'utente, anziché consentire che una foglia `mutable` annulli silenziosamente un vincolo superiore.

Rimuovere, spostare, deprecare o modificare la policy di un nodo protetto è una modifica sensibile. Spostare un nodo sotto un genitore meno restrittivo non deve nascondere la precedente policy. Il confronto deve considerare la policy effettiva prima e dopo la modifica.

### 13.3 Estensione agli artefatti associati

[P] Estendere la stessa governance, dove semanticamente appropriato, agli enunciati dei teoremi obbligatori, alle definizioni Lean che rappresentano il comportamento protetto, alle regole di verifica, alle istruzioni e ai workflow. Un cambio della tecnica di prova che conserva l'enunciato non è necessariamente una modifica della specifica. Una modifica al codice che conserva il comportamento protetto non richiede automaticamente autorizzazione: l'agente deve poter correggere bug e rifattorizzare l'implementazione per soddisfare una spec stabile.

Il compilatore può rilevare cambiamenti a file, definizioni o enunciati, ma non può sempre stabilire se il loro significato è cambiato. Quando non è in grado di discriminare, restituisce un warning conservativo, distinto dalla certezza che sia cambiato il requisito.

### 13.4 Warning e protocollo operativo

Prima di scrivere, l'agente usa `spec get`, `spec context`, `spec impact` o un'operazione `--dry-run` per conoscere le policy coinvolte. Un update protetto effettuato comunque deve riuscire se è strutturalmente valido, restituendo un warning.

```text
$ spec node update S042 --file patch.json
[W601] Protected specification modified: S042
Effective policy: approval_required (inherited from S010)
User approval was expected before editing; governance is advisory.
```

L'output testuale può andare su `stderr`; il warning strutturato deve essere presente anche nel risultato JSON per consentire a un agente di elaborarlo programmaticamente. Non richiedere un flag `--approved` per riuscire. Un'annotazione opzionale sull'intenzione della modifica può aiutare la tracciabilità, ma non rappresenta una prova di autorizzazione e non è richiesta.

Anche `spec run` deve poter segnalare modifiche dirette alle fonti protette confrontandole con una baseline disponibile (ultima revisione verificata o riferimento Git configurato). Se non esiste baseline, il sistema deve dichiarare che non è stato possibile confrontare. I warning possono essere mostrati in dashboard, ma non devono trasformarsi in un sistema di approvazione della libreria.

### 13.5 Rischio di modifica opportunistica

L'agente non dovrebbe indebolire una specifica, una proprietà o un test per far passare la compilazione quando il vero problema è l'implementazione. Le istruzioni fondamentali devono esplicitare questa regola. Se il comportamento richiesto cambia effettivamente, l'agente può proporre la modifica delle spec, ottenere il consenso quando necessario e rigenerare le evidenze. Il core non deve dichiarare di avere impedito un comportamento opportunistico soltanto perché ha emesso un warning.

---

<a id="14-instruction-engine-e-bootstrap-degli-agenti"></a>
## 14. Instruction Engine e bootstrap degli agenti

### 14.1 Obiettivo

[R] Il progetto deve offrire un comando fondamentale che ritorni le informazioni tipicamente contenute in `AGENTS.md`: best practice, convenzioni, preferenze dell'utente, regole architetturali, modalità operative e comandi di verifica. L'agente non deve ricevere necessariamente tutte le istruzioni contemporaneamente; deve poter richiedere quelle pertinenti alla fase, al linguaggio, al componente e al task.

La libreria non legge automaticamente altre conversazioni. L'utente e l'agente possono trasferire esplicitamente le preferenze emerse in altri progetti o chat, creare record, modificarli e importarli/esportarli. [P] Profili riusabili tra repository possono essere supportati in futuro; per l'MVP le istruzioni versionate del progetto sono sufficienti.

### 14.2 Modello delle istruzioni

```json
{
  "id": "I025",
  "kind": "instruction",
  "category": "formalization_guideline",
  "scope": {"language": "lean", "component": null},
  "stages": ["formalization", "review"],
  "priority": "required",
  "instruction": "Prefer concrete executable models over unnecessary abstractions",
  "reason": "Make the formal model useful for implementation",
  "policy": "approval_required",
  "status": "active"
}
```

Categorie possibili: `best_practice`, `user_preference`, `coding_convention`, `architectural_rule`, `testing_rule`, `formalization_guideline`, `tooling_rule`, `review_checklist`, `workflow_rule`. La priorità può distinguere istruzioni richieste, preferenze e suggerimenti. La priorità indica il comportamento atteso dall'agente, non rende automaticamente verificabile un'istruzione.

### 14.3 Scope, precedenza e conflitti

Gli scope possono essere globali, di progetto, dominio, componente, percorso, linguaggio, workflow, fase e task. Le istruzioni più specifiche integrano quelle generali, ma non devono automaticamente annullare una regola protetta. Gli scope possono sovrapporsi senza essere una gerarchia lineare: un'istruzione Lean e un'istruzione di sicurezza di dominio possono applicarsi entrambe.

[P] Il resolver restituisce origine, priorità, applicabilità e conflitti strutturalmente identificabili. Non deve dichiarare di comprendere o risolvere deterministicamente ogni contraddizione tra frasi naturali. In caso di conflitto semantico, l'agente deve applicare le istruzioni di autorità superiore oppure chiedere un chiarimento. Le regole del progetto non possono sovrascrivere policy di livello superiore della piattaforma o istruzioni esplicite dell'utente corrente.

### 14.4 Comandi

```bash
spec guide
spec instructions list
spec instructions get I025
spec instructions query --language lean --stage formalization
spec instructions query --symbol wallet.transfer --stage implementation
spec instructions search "error handling"
spec instructions create --file instruction.json
spec instructions update I025 --file patch.json
```

Il naming è proposto. Le API devono condividere il medesimo sistema di record, revisioni, governance e query utilizzato dalle altre entità, evitando CRUD duplicati senza necessità.

### 14.5 Bootstrap iniziale: `spec guide`

`spec guide` è il punto di ingresso universale. Deve restituire un contesto molto breve che consenta a un agente appena entrato nella repository di capire come lavorare. Contenuto minimo: istruzioni globali obbligatorie, descrizione essenziale del progetto, protocollo di governance, workflow disponibili o task attivo, comandi per query, contesto, modifiche e verifiche.

```json
{
  "project": "wallet",
  "protocol_version": 1,
  "instructions": [
    "Query applicable specifications before editing code",
    "Request approval before modifying protected specifications",
    "Follow the current workflow stage",
    "Always run spec run for final verification"
  ],
  "active_tasks": [],
  "available_workflows": ["feature", "bugfix", "refactor"],
  "commands": {
    "start": "spec workflow start",
    "current": "spec workflow current",
    "context": "spec context",
    "instructions": "spec instructions",
    "verify": "spec run"
  }
}
```

Il risultato non deve contenere tutta la documentazione, tutte le prove o tutti i workflow. Deve indicare i riferimenti e il comando successivo appropriato.

### 14.6 AGENTS.md minimo

[P] Conservare un piccolo `AGENTS.md` di bootstrap generabile da `spec init`, perché un agente deve conoscere l'esistenza della CLI. Per esempio:

```markdown
# Repository agent protocol

Before working on this repository, run `spec guide`.
Follow the configured workflow and retrieve instructions for the current stage.
Query applicable specifications before editing code.
Request user approval before changing protected specifications.
Use `spec run` for verification; application tests are always included.
```

Il file non è la fonte primaria di tutte le istruzioni. Se ne esiste già uno, `spec init` non deve sovrascriverlo senza consenso; può proporre un'aggiunta o generare un frammento di bootstrap. Un agente che non legge automaticamente `AGENTS.md` può ricevere la stessa indicazione dall'utente.

---

<a id="15-workflow-engine"></a>
## 15. Workflow Engine

### 15.1 Obiettivo e configurabilità

[R] Il sistema deve scandire il workflow dell'agente in fasi. La guida iniziale è un punto essenziale; le fasi successive vengono definite dall'utente insieme all'agente. L'agente deve poter richiedere, in base allo stato corrente, le istruzioni necessarie per completare quella fase e sapere come proseguire.

Non imporre un processo universale. L'ordine specifiche → Lean → test → codice → verifica → review → nuova verifica è un esempio significativo, non una sequenza obbligatoria per tutti i progetti. Un utente può scegliere di integrare scrittura delle spec e Lean nella stessa fase, introdurre review intermedie, richiedere test prima di modificare il codice, saltare Lean per un task che non coinvolge logica formalizzabile o richiedere più cicli di verifica.

### 15.2 Definizione del workflow

[P] Rappresentare i workflow come macchine a stati con una fase iniziale, fasi identificabili, transizioni esplicite, condizioni, cicli e stati terminali. Nell'MVP usare uno schema dichiarativo semplice, senza introdurre un linguaggio di programmazione per l'orchestrazione.

Ogni fase può dichiarare: ID stabile, titolo breve, istruzioni o riferimenti a istruzioni, selettori di contesto, risultati attesi, controlli oggettivi, attestazioni attese dall'agente, transizioni possibili, condizioni di successo/fallimento, eventuale stato terminale. Le condizioni devono essere espresse con un insieme ristretto di predicati supportati (`run.passed`, `review.reported`, `lean.required_proofs.passed`, ecc.), non con `eval` arbitrario.

```json
{
  "id": "feature",
  "revision": 3,
  "initial_stage": "guidance",
  "terminal_stages": ["completed", "cancelled"],
  "stages": {
    "guidance": {
      "instructions": ["Understand request", "Retrieve project context", "Resolve modification policies"],
      "expected_outputs": ["task_scope", "affected_specs"],
      "transitions": [{"to": "specification", "when": "agent_reported_done"}]
    },
    "specification": {
      "instructions": ["Define desired behavior", "Respect protected specifications"],
      "context": ["affected_specs", "applicable_instructions"],
      "transitions": [{"to": "formalization", "when": "agent_reported_done"}]
    },
    "formalization": {
      "instructions": ["Write concrete Lean models and required proofs when applicable"],
      "context": ["affected_specs", "related_lean", "formalization_guidelines"],
      "transitions": [
        {"to": "test_design", "when": "formalization_ready"},
        {"to": "specification", "when": "requirements_need_revision"}
      ]
    },
    "test_design": {
      "instructions": ["Implement tests and relevant conformance checks"],
      "transitions": [{"to": "implementation", "when": "agent_reported_done"}]
    },
    "implementation": {
      "instructions": ["Read spec and Lean", "Implement code", "Update candidate bindings"],
      "transitions": [{"to": "verification", "when": "agent_reported_done"}]
    },
    "verification": {
      "instructions": ["Run spec run and inspect all diagnostics"],
      "transitions": [
        {"to": "review", "when": "current_run_passed"},
        {"to": "implementation", "when": "implementation_check_failed"},
        {"to": "formalization", "when": "formal_check_failed"}
      ]
    },
    "review": {
      "instructions": ["Review code against specs, Lean and applicable instructions"],
      "transitions": [
        {"to": "final_verification", "when": "review_reported_done"},
        {"to": "implementation", "when": "changes_required"}
      ]
    },
    "final_verification": {
      "instructions": ["Run spec run again on current snapshot"],
      "transitions": [
        {"to": "completed", "when": "current_run_passed"},
        {"to": "implementation", "when": "implementation_check_failed"},
        {"to": "formalization", "when": "formal_check_failed"}
      ]
    },
    "completed": {},
    "cancelled": {}
  }
}
```

È uno schema esemplificativo. La lista dei predicati, la gestione di più transizioni contemporaneamente applicabili, i fallback e l'annullamento vanno definiti prima di implementare l'API. In presenza di più percorsi plausibili, il motore deve mostrare le alternative con motivazione, non scegliere arbitrariamente un percorso semantico per l'agente.

### 15.3 Esempio grafico

```mermaid
flowchart TD
  G[Guida iniziale] --> S[Specifiche]
  S --> L[Lean]
  L -->|Requisito da riesaminare| S
  L --> T[Implementazione test]
  T --> C[Implementazione codice]
  C --> V{spec run}
  V -->|Errore applicativo| C
  V -->|Errore formale| L
  V -->|Successo| R[Review]
  R -->|Correzioni| C
  R -->|Review terminata| F{spec run finale}
  F -->|Errore applicativo| C
  F -->|Errore formale| L
  F -->|Successo| D[Completato]
```

Eventuali cambiamenti alle spec nel ciclo di correzione devono tornare a una fase appropriata e rispettare la governance. Un agente non deve modificare il requisito per eliminare automaticamente un errore della fase implementativa.

### 15.4 Workflow differenziati

| Workflow esemplificativo | Fasi possibili |
|---|---|
| Feature | Guida → spec → Lean → test → codice → verifica → review → verifica finale |
| Bugfix | Guida → riproduzione → spec esistenti → test di regressione → fix → verifica |
| Refactoring | Guida → impatto → baseline → refactoring → verifica → review |
| Modifica architetturale | Guida → analisi → eventuale richiesta utente → decisioni/spec → modello → implementazione → verifica |
| Quick fix | Guida → contesto → correzione → verifica |

Una libreria può fornire template opzionali, ma l'utente deve poter definire le proprie fasi e non essere obbligato a conformarsi agli esempi. Un task può richiedere un'iterazione o una transizione diversa senza modificare permanentemente la definizione del workflow, secondo le policy configurate.

### 15.5 Task e checkpoint

Un task è un'istanza del workflow, associata a una revisione definita del workflow, un obiettivo e uno stato. Deve poter essere ripreso da una sessione o agente differente senza dipendere dalla cronologia della chat.

```json
{
  "id": "T012",
  "goal": "Implement account transfers",
  "workflow": "feature",
  "workflow_revision": 3,
  "stage": "implementation",
  "state": "active",
  "visited_stages": ["guidance", "specification", "formalization", "test_design"],
  "affected_specs": ["S042", "S051"],
  "pending": ["Implement transaction rollback", "Run verification"],
  "last_run": "R018",
  "checkpoint": 4
}
```

La cronologia deve conservare transizioni, motivo o condizione di passaggio, attestazioni, run ID associati, revisioni osservate e decisioni rilevanti. Non è necessario conservare conversazioni integrali o ragionamenti privati del modello. Una fase attraversata in passato può tornare incompleta in seguito a modifiche; `visited_stages` non equivale a una certificazione permanente.

Se sono presenti più task attivi, l'agente deve indicare un task esplicito o risolverlo attraverso un contesto di sessione/worktree non ambiguo. Non far avanzare il task sbagliato per effetto di una variabile globale condivisa.

### 15.6 Comandi e recupero progressivo

```bash
spec workflow list
spec workflow create --file workflow.json
spec workflow update feature --file patch.json
spec workflow start feature --task "Implement account transfers"
spec workflow current --task T012
spec workflow next --task T012 --outcome done
spec workflow next --task T012 --to implementation --reason "Model-code mismatch"
spec workflow back --task T012 --to specification
spec workflow status --task T012
spec workflow history --task T012
spec workflow resume T012
spec workflow cancel --task T012
```

`current` è idempotente e non avanza lo stato. `next` registra una transizione esplicita, verifica le condizioni oggettive applicabili e restituisce la nuova fase e le istruzioni pertinenti. `back` consente un ritorno tracciato, non cancella la storia. L'aggiornamento della definizione di un workflow non deve cambiare silenziosamente i task esistenti: fissare la revisione all'avvio o richiedere una migrazione esplicita.

Esempio di output di `current`:

```json
{
  "task": "T012",
  "stage": "formalization",
  "instructions": ["Read affected specs", "Write concrete Lean definitions", "Prove required invariants"],
  "context_refs": ["S042", "S051", "I025"],
  "expected_outputs": ["formal_model", "required_theorems"],
  "checks": ["lean.build", "lean.required_proofs"],
  "possible_transitions": ["test_design", "specification"]
}
```

### 15.7 Gate oggettivi e istruzioni dichiarative

| Categoria | Esempio | Semantica |
|---|---|---|
| Advisory | Preferire funzioni pure | Istruzione, nessun controllo oggettivo implicito |
| Expected | Effettuare una review | Attestazione dell'agente; non prova che la review sia stata buona |
| Verified | Eseguire `spec run` sullo snapshot corrente con esito positivo | Condizione verificabile attraverso un risultato registrato |

[P] Il workflow può rifiutare una transizione se un gate oggettivo configurato è insoddisfatto. Questo non è un controllo dell'autorizzazione sulle spec: non usare un gate tecnico per trasformare il flag di governance in un RBAC. L'utente o l'agente può configurare fasi che si limitano a suggerire il percorso. Una review attestata deve essere etichettata diversamente da un test eseguito.

In TDD una suite fallita durante la fase red può rappresentare il risultato atteso. `spec run` conserva comunque il suo esito tecnico fallito; il workflow interpreta quel risultato contestualmente. La verifica finale può richiedere successo della suite completa. Il motore non deve alterare l'exit code del compilatore per far sembrare riusciti test falliti.

### 15.8 Validazione delle definizioni

Verificare fase iniziale esistente, riferimenti a stati e istruzioni, stati terminali, predicati supportati, raggiungibilità e presenza di transizioni ambigue dove rilevabile. I cicli sono intenzionali: non rifiutarli tutti. Segnalare stati senza uscita inattesa, ma distinguere gli stati terminali o di attesa. Il workflow non deve assumere che il numero di fasi attraversate rappresenti una percentuale esatta di completamento, soprattutto con cicli.

---

<a id="16-ricerca-e-context-engine"></a>
## 16. Ricerca e Context Engine

### 16.1 Finalità

[R] L'agente deve poter interrogare la base di conoscenza senza leggere interamente la documentazione. L'interfaccia deve supportare ricerca precisa e recupero selettivo. La ricerca semantica è una funzionalità desiderata, da affiancare a meccanismi deterministici, non il fondamento della correttezza del retrieval.

### 16.2 Modalità complementari

| Modalità | Tecnologia candidata | Uso |
|---|---|---|
| Ricerca esatta | Indice di ID e nomi qualificati | Identificativi, simboli, teoremi, codici diagnostici |
| Ricerca strutturata | SQLite e filtri tipizzati | Kind, scope, stato, policy, revisione, relazione |
| Full-text | SQLite FTS5 / BM25 | Termini, frasi, concetti lessicali, messaggi d'errore |
| Semantica | Embedding locali e indice vettoriale | Concetti simili espressi con vocaboli differenti |
| Relazionale | Attraversamento del grafo | Dipendenze, antenati, invarianti e artefatti associati |
| Ibrida | Fusione ranking lessicale/semantico e filtri | Ricerca esplorativa con più segnali |

[P] Iniziare con query strutturate, esatte, full-text e grafo; introdurre la ricerca semantica con un backend opzionale, per esempio sqlite-vec e un modello embedding locale. Una ricerca semantica non deve richiedere un LLM generativo incorporato. Se si offre un backend remoto opzionale, deve essere esplicito e non inviare la repository senza consenso.

### 16.3 Priorità e budget

Il Context Engine riceve query, task, fase, simboli/componenti e limite di token o dimensione. Costruisce un contesto composto da istruzioni applicabili, specifiche, policy, modelli Lean, dichiarazioni di teoremi, eventuali test o diagnostica.

Ordine proposto: recupero esatto dei target; risoluzione deterministica di regole e policy obbligatorie; espansione delle dipendenze necessarie; aggiunta di informazioni facoltative con ranking testuale o semantico; deduplicazione e selezione delle proiezioni più utili. I vincoli obbligatori non possono essere eliminati silenziosamente da un ranking a bassa similarità. Se superano il budget, restituire una diagnostica `REQUIRED_CONTEXT_EXCEEDS_BUDGET` e proporre una segmentazione esplicita.

[P] Supportare budget in token stimati, specificando tokenizer o metodo di stima, e limiti in byte/record per client senza tokenizer disponibile. L'output deve indicare eventuali troncamenti, cursore di paginazione e conteggi. Non presentare una stima come esatta per qualunque LLM.

### 16.4 Proiezioni e granularità

```bash
spec get S042
spec query --kind invariant --scope wallet --policy approval_required
spec search "transaction rollback" --k 8
spec context --symbol wallet.transfer --stage implementation --max-tokens 5000
spec context --spec S042 --level contract
spec context --spec S042 --level model
spec context --spec S042 --level proofs
spec context --task T012 --stage review --max-tokens 5000
```

Le proiezioni `contract`, `model`, `proofs`, `full` sono esempi. Durante l'implementazione l'agente dovrebbe ricevere principalmente intent, comportamento, modelli, enunciati dei teoremi e policy. Durante il debugging Lean può richiedere il corpo delle prove, lemmi, errori di compilazione e dipendenze formali. Durante la review deve poter recuperare anche revisioni e risultati delle verifiche. La query non deve includere automaticamente grandi log o tutti i file Lean.

### 16.5 Esempio di risposta del context engine

```json
{
  "task": "T012",
  "stage": "implementation",
  "revision": "snapshot-a31c",
  "required": [
    {"id": "S042", "kind": "contract", "effective_policy": "approval_required"},
    {"id": "S051", "kind": "invariant", "effective_policy": "approval_required"},
    {"id": "I025", "kind": "instruction"}
  ],
  "formal": [{"id": "L042", "definition": "Wallet.transfer", "projection": "definition_and_statements"}],
  "related": [{"id": "S020", "kind": "module"}],
  "latest_diagnostics": [],
  "budget": {"limit": 5000, "estimated_tokens": 2400},
  "truncated": false,
  "omitted_optional": 2
}
```

Il risultato effettivo deve includere il contenuto richiesto oppure riferimenti espliciti da recuperare secondo il tipo di proiezione, senza costringere l'agente a chiamate inutili per ogni campo.

### 16.6 Aggiornamento degli indici

Gli indici devono essere ricostruibili, associati a una revisione delle fonti e invalidati quando cambiano i record. Gli embedding devono riportare versione del modello, modalità di chunking e testo o proiezione utilizzata. L'indice semantico non è fonte autorevole. Se non è disponibile o non è aggiornato, la CLI può ripiegare sulle query esatte/strutturate e segnalarlo. Il grafo e la policy effettiva devono provenire dalla revisione corrente, non da embedding obsoleti.

---
<a id="17-contratti-cli-e-service-layer"></a>
## 17. Contratti CLI e service layer

### 17.1 Requisiti della CLI

[R] Python e Typer costituiscono lo stack scelto per l'interfaccia primaria. La CLI deve essere facilmente utilizzabile da agenti attraverso invocazioni shell, senza richiedere interazioni visuali, wizard o conferme interattive per le normali operazioni.

[P] Usare output JSON compatto predefinito per i comandi machine-first. Eventuali modalità `--format text`, `--pretty` o `--human` sono accessorie. `stdout` deve contenere il risultato strutturato, mentre `stderr` ospita log di progresso, diagnostica visuale opzionale e warning testuali. I warning rilevanti devono essere presenti anche nell'envelope JSON. Non mescolare progress bar, log subprocess e JSON nello stesso stream di output.

I comandi devono supportare un root di progetto esplicito, input da file o stdin, validazione schema, exit code stabili, operazioni batch, modalità dry-run per le modifiche, paginazione ove pertinente e identificatori stabili. Un agente deve poter interrogare gli schemi per comprendere i parametri senza dover leggere la documentazione completa.

### 17.2 Catalogo dei comandi proposti

| Comando | Responsabilità |
|---|---|
| `spec init` | Inizializza configurazione, storage, bootstrap e template opzionali |
| `spec doctor` | Verifica prerequisiti, Lean, runner, compatibilità, storage |
| `spec guide` | Guida iniziale, protocollo e prossimo passo |
| `spec overview` | Panoramica del progetto in formato strutturato |
| `spec schema` | Schemi dei record, input e output, versione del protocollo |
| `spec node create/update/delete` | CRUD delle unità di conoscenza |
| `spec edge add/remove` | CRUD delle relazioni |
| `spec apply` | Applica un insieme atomico di operazioni strutturate |
| `spec get ID` | Recupero puntuale e policy effettiva |
| `spec query` | Filtri strutturati e selezione delle proiezioni |
| `spec search` | Ricerca esatta, testuale, semantica o ibrida |
| `spec context` | Contesto mirato a task, fase, simbolo o spec |
| `spec impact` | Analisi diretta e transitiva, governance e invalidazioni |
| `spec bind` | Registra o aggiorna un collegamento candidato al codice |
| `spec bindings list/get` | Ispeziona binding, fingerprint e revisioni |
| `spec coverage` | Copertura di simboli, spec e verifiche richieste |
| `spec formal list/get` | Ispeziona modelli, dichiarazioni, proprietà e prove |
| `spec inspect` | Diagnostica statica o parziale, senza sostituire `spec run` |
| `spec run` | Pipeline completa con test applicativi sempre eseguiti |
| `spec status` | Stato attuale, last run, last verified state |
| `spec diff` | Confronta revisione corrente e baseline dichiarata |
| `spec audit` | Controlla incoerenze rilevabili, orfani, policy e copertura |
| `spec runs list/get` | Storico, risultati e diagnostica delle esecuzioni |
| `spec instructions ...` | Gestisce e interroga istruzioni e best practice |
| `spec workflow ...` | Definisce, avvia, prosegue e riprende workflow |
| `spec index rebuild` | Ricostruisce indici derivati |
| `spec render` | Genera documentazione, grafici e report umani |
| `spec dashboard` | Avvia il frontend NiceGUI opzionale |

Il catalogo è un disegno dell'interfaccia completa; non tutti i comandi devono essere presenti nell'MVP. I comandi `verify` eventualmente introdotti come alias devono avere la stessa semantica documentata del comando a cui rimandano.

### 17.3 Esempi di invocazione

```bash
# Inizializzazione e guida
spec init
spec guide
spec schema --kind contract

# Query e modifica strutturata
spec query --kind contract --scope wallet
spec node create --file new-spec.json
spec node update S042 --file patch.json --expected-revision 3 --dry-run
spec node update S042 --file patch.json --expected-revision 3
spec edge add --from S051 --to S042 --type constrains

# Binding candidato e verifica
spec bind S042 --symbol wallet.transfer.transfer --path src/wallet/transfer.py
spec impact --spec S042
spec run
spec status

# Documentazione e dashboard
spec render --format markdown --scope wallet --output docs/generated.md
spec dashboard
```

### 17.4 Envelope machine-first

```json
{
  "schema_version": 1,
  "command": "node.update",
  "ok": true,
  "data": {"id": "S042", "revision": 4},
  "warnings": [{"code": "W601", "entity": "S042", "effective_policy": "approval_required"}],
  "invalidated": ["E093"],
  "meta": {"project": "wallet", "dry_run": false}
}
```

Non è necessario ripetere metadati voluminosi in ogni record. Definire un envelope stabile con eventuali proiezioni compatte. Per risultati paginati includere cursore, ordinamento e indicazione di revisione. Per output molto voluminosi valutare NDJSON esplicitamente selezionato, mai mescolato implicitamente all'output standard.

### 17.5 Service layer

Proposta di interfacce indipendenti dalle UI:

```python
from typing import Protocol


class SpecificationService(Protocol):
    def get(self, entity_id: str): ...
    def query(self, filters): ...
    def apply(self, operations, *, dry_run: bool = False): ...


class CompilationService(Protocol):
    def run(self, request): ...
    def status(self, project_id: str): ...


class WorkflowService(Protocol):
    def start(self, workflow_id: str, goal: str): ...
    def current(self, task_id: str): ...
    def transition(self, task_id: str, request): ...


class ContextService(Protocol):
    def build(self, request): ...
```

I tipi di richiesta e risposta effettivi saranno modelli espliciti, non oggetti dinamici indefiniti. Gli esempi mostrano la separazione concettuale. Il service layer gestisce transazioni, validazione, governance, aggiornamento indici e diagnostica. Typer e NiceGUI sono adapter di presentazione.

### 17.6 Estensibilità

[P] Definire interfacce per storage, adapter di linguaggio, runner, indicizzatore, renderer e verificatore formale. L'implementazione iniziale può supportare Python come linguaggio applicativo e Lean 4 come formalismo. Il fatto che la libreria sia scritta in Python non deve impedire di collegarla successivamente a progetti in Rust, TypeScript, Go o altri linguaggi.

Un futuro server MCP potrebbe esporre le stesse operazioni agli agenti che preferiscono tool call strutturate. MCP non è richiesto per il core né deve diventare l'interfaccia primaria. Non aggiungere un framework agentico o servizi cloud obbligatori solo per offrire questa estensione.

---

<a id="18-generazione-della-documentazione-umana"></a>
## 18. Generazione della documentazione umana

### 18.1 Principio

[R] La documentazione e i grafici per gli esseri umani vengono compilati a partire dalla rappresentazione machine-first. Non obbligare l'agente a mantenere due descrizioni dello stesso comportamento, una strutturata e una discorsiva. La documentazione generata è una proiezione della fonte primaria, non un input autorevole alternativo.

I record possono contenere testo naturale utile all'agente, ma il rendering deve essere responsabile di gerarchia visiva, organizzazione del testo, terminologia leggibile, tabelle, diagrammi e collegamenti. La produzione di una vista umana non deve richiedere un LLM, salvo un eventuale passaggio opzionale esterno per riscrittura editoriale.

### 18.2 Tipologie di output

| Vista | Contenuto |
|---|---|
| Project overview | Visione del dominio, moduli, componenti, stato e istruzioni essenziali |
| Specifiche | Requisiti, contratti, vincoli e invarianti organizzati per gerarchia |
| Architecture report | Componenti, decisioni, motivazioni e relazioni |
| Formal report | Modelli Lean, enunciati, assunzioni, stato delle prove |
| Traceability report | Collegamenti spec → Lean → codice → test |
| Governance report | Policy dichiarate, effettive e relative fonti |
| Verification report | Ultima run, storico, risultati, diagnostica e limiti |
| Workflow documentation | Definizioni, fasi, transizioni e istruzioni |
| Impact report | Entità interessate e potenziali effetti di una modifica |

[P] Supportare Markdown e HTML come primi formati, Mermaid/DOT/SVG per diagrammi e grafi. PDF può essere un backend successivo. Evitare di introdurre dipendenze pesanti per l'esportazione se l'utente utilizza soltanto la CLI.

### 18.3 Comandi

```bash
spec render --format markdown --scope wallet
spec render --format html --view architecture
spec render --format markdown --view verification --run R019
spec render --graph dependencies --format svg
spec render --graph architecture --format mermaid
spec render --graph verification --scope wallet --format dot
spec render --view workflow --workflow feature --format html
```

Il renderer deve permettere filtri per scope, ID, tipo, profondità e revisione. I grafi grandi devono poter essere ridotti a sottografi o aggregati a livello di modulo. I report devono includere data/revisione dei dati, indicazioni di freschezza, stato delle verifiche e riferimenti navigabili alle entità originarie.

### 18.4 Determinismo e riproducibilità

A parità di snapshot, configurazione, template e versione del renderer, la stessa proiezione dovrebbe produrre contenuto equivalente. Timestamp di generazione e metadati ambientali possono essere separati se si desidera confrontare output byte per byte. I diagrammi non devono essere salvati come fonti da aggiornare manualmente a ogni modifica. Il renderer deve mostrare informazioni mancanti o non verificate invece di inventare descrizioni, proprietà o numeri.

---

<a id="19-dashboard-nicegui"></a>
## 19. Dashboard NiceGUI

### 19.1 Requisiti

[R] Il progetto deve offrire un frontend avviabile tramite NiceGUI per le funzionalità destinate agli esseri umani: osservare grafici e documentazione, effettuare ricerche, esplorare i collegamenti, consultare risultati, workflow e stato del progetto. Deve usare la stessa base di conoscenza della CLI.

[P] NiceGUI è una dipendenza opzionale installabile con un extra (`groundcontrol[ui]`). Il core non importa NiceGUI durante l'uso normale della CLI. L'interfaccia visuale utilizza il service layer Python direttamente, senza chiamare la CLI attraverso subprocessi per le normali operazioni. Nessuna decisione semantica deve risiedere esclusivamente nella UI.

### 19.2 Avvio e configurazione

```bash
spec dashboard
spec dashboard --project ./my-project --port 8080
spec dashboard --read-only
spec dashboard --native
```

Il supporto della modalità desktop nativa è opzionale e dipende dall'ambiente. Il default proposto è un server locale su `127.0.0.1`, porta configurabile, apertura nel browser. L'uso remoto o multiutente non fa parte dell'MVP e richiederebbe una progettazione di sicurezza distinta. La governance delle spec rimane advisory anche nella UI e non sostituisce le protezioni di accesso del server.

### 19.3 Navigazione e layout

```text
┌───────────────────────────────────────────────────────────────────┐
│ GroundControl | Project: wallet | Snapshot: a31c | Last run: FAIL │
├────────────────┬──────────────────────────────────────────────────┤
│ Overview       │ Project overview                                 │
│ Knowledge      │                                                  │
│ Specifications │ Specs     Current bindings  Lean proofs  Tests   │
│ Lean           │ 128       94/98             32/34        248/250 │
│ Bindings       │                                                  │
│ Workflows      │ Verification history      Recent diagnostics     │
│ Instructions   │ [chart]                   S042 stale binding     │
│ Verification   │                           S051 proof failed      │
│ Search         │                                                  │
└────────────────┴──────────────────────────────────────────────────┘
```

Il layout è illustrativo; valori e contatori sono simulati. La UI deve distinguere chiaramente la revisione osservata, l'ultima esecuzione e l'ultima configurazione verificata. Un workspace con un run storico positivo ma modifiche non verificate non deve apparire interamente «verde».

### 19.4 Overview

Mostrare nome progetto, snapshot, stato attuale, ultima run, ultima run riuscita, contatori di entità e coperture con denominatori espliciti, errori recenti, task attivi, spec protette coinvolte e trend delle verifiche. Separare le seguenti metriche: copertura dei simboli obbligatori, binding correnti, modelli Lean presenti, teoremi richiesti verificati, test eseguiti e superati, conformità configurata.

Non sommare tali metriche in una percentuale di correttezza universale. La UI può offrire indicatori per categoria, per esempio «32 proprietà obbligatorie su 34 controllate», non «94% del software è corretto».

### 19.5 Knowledge Graph Explorer

Funzionalità: visualizzare gerarchia e relazioni, selezionare un nodo, aprire dettagli, navigare verso dipendenze e dipendenti, filtrare per kind/scope/policy/stato, evidenziare i percorsi tra spec e codice, mostrare riferimenti Lean e test, eseguire analisi d'impatto su un sottografo.

[P] ECharts è un candidato per grafi interattivi, con zoom, pan, tooltip e selezione. Mermaid è un candidato per diagrammi gerarchici e workflow. Graphviz può essere impiegato per esportazioni statiche. Evitare un grafo monolitico con migliaia di nodi: partire da una radice o query, caricare progressivamente vicini e livelli successivi, consentire aggregazione per modulo e indicare quando il grafo è filtrato o incompleto.

### 19.6 Specifications Explorer

Visualizzare specifiche in forma umana generata, tipo, ID, gerarchia, versione, stato, intent, comportamento, errori, assunzioni, policy dichiarata ed effettiva, motivazione, simboli collegati, modelli Lean, test ed evidenze. Consentire filtri, diff tra revisioni e navigazione verso le entità correlate.

[P] L'MVP può essere prevalentemente read-only. L'editing visuale di spec e relazioni è un'estensione utile, ma deve usare le stesse API di validazione, revisioni e warning della CLI. Non costruire un editor separato che scriva direttamente file ignorando le relazioni o perda metadati.

### 19.7 Lean Explorer

Mostrare file, moduli, definizioni, tipi, enunciati dei teoremi, corpo delle prove su richiesta, assunzioni, dipendenze note, stato delle build, risultati dei controlli sugli assiomi e collegamenti alle spec. Le viste devono distinguere modello compilato, proprietà richiesta dimostrata, proprietà non richiesta, prova fallita e conformità al codice. Esporre posizione sorgente e messaggio del compilatore quando disponibili.

### 19.8 Code Bindings

Visualizzare simboli qualificati, file, kind, specifiche collegate, stato candidato e stato verificato, fingerprint correnti e precedenti, dipendenze e motivo dell'invalidazione. Evidenziare simboli mancanti, ambigui e non coperti quando la copertura è obbligatoria. Consentire confronto fra revisioni e apertura del sorgente nel contesto appropriato, senza esporre file esterni alla root autorizzata.

### 19.9 Workflows e task

Mostrare definizioni dei workflow come diagrammi di stati, istruzioni associate, transizioni e gate, task attivi, fase corrente, cronologia, risultati attesi, attestazioni e run collegati. L'utente deve poter osservare il progresso registrato senza chiedere continuamente aggiornamenti all'agente. Non mostrare o inventare il ragionamento interno dell'LLM. Un workflow ciclico non deve essere rappresentato da una percentuale esatta di completamento se tale percentuale non è definibile.

La configurazione visuale dei workflow è un'estensione possibile. Inizialmente è sufficiente visualizzare la definizione e lo stato. Se si introduce editing, assicurare validazione e revisionamento e non modificare retroattivamente i task legati a vecchie revisioni.

### 19.10 Instructions e governance

Consultare preferenze, best practice, regole architetturali e istruzioni per fase, linguaggio e componente. Esporre origine, priorità, scope, policy e potenziali conflitti. Consentire la ricerca di tutte le specifiche protette e visualizzare i warning generati dalle modifiche. La dashboard non deve richiedere di registrare o approvare l'autorizzazione dell'utente per consentire modifiche; la responsabilità rimane nel dialogo tra agente e utente.

### 19.11 Verification e storico

Visualizzare run ID, timestamp, snapshot, esito complessivo, durata, risultati per controllo, test superati/falliti/saltati, errori di raccolta, proof checker, conformità, controesempi, timeout, invalidazioni e aggiornamento del lockfile. Consentire filtri per spec, controllo, stato e intervallo temporale. Grafici utili: run riuscite/fallite, durata per fase, numero di invalidazioni, copertura nel tempo, frequenza di mismatch e iterazioni per task.

I dati devono derivare dallo storico reale. Se non esistono run, mostrare uno stato vuoto informativo, non dati simulati nella dashboard operativa. Una run fallita può contenere prove Lean passate e test falliti; il dettaglio deve conservarli.

[P] Possibile azione manuale «Run verification» che avvia il service layer, con log e stato aggiornati. Deve eseguire gli stessi controlli di `spec run`, non una versione ridotta. L'MVP può limitarsi alla consultazione e lasciare l'avvio alla CLI.

### 19.12 Ricerca unificata e documentazione

Un campo di ricerca deve interrogare gli stessi motori esatti, testuali, strutturati e semantici disponibili agli agenti. Filtri per spec, Lean, codice, istruzioni, workflow, evidenze e scope. Ogni risultato mostra ID, titolo, tipo, breve anteprima derivata, policy e link alla pagina pertinente. Consentire generazione/esportazione di una vista documentale circoscritta a un dominio o ai risultati di una query, indicando l'eventuale incompletezza del contesto.

### 19.13 Reattività e concorrenza

[P] Aggiornare le viste dopo modifiche CLI tramite revisione dello storage, polling o watcher (es. Watchdog), evitando di ricaricare integralmente il grafo a ogni evento. Se il watcher osserva uno stato multi-file parziale, attendere un commit coerente o mostrare stato in aggiornamento. La dashboard deve poter rilevare un nuovo `spec run` e leggere lo storico senza interferire con il processo.

Build Lean e test possono essere lenti: non eseguirli nel thread o event loop dell'interfaccia. Usare un job locale controllato con timeout, aggiornamento incrementale dei log e stato finale. Non promettere esecuzioni persistenti dopo la chiusura del server, salvo introdurre esplicitamente un servizio dedicato. Le scritture concorrenti devono rispettare controllo di revisione e atomicità condivisi con la CLI.

### 19.14 Componenti tecnologici candidati

| Componente | Tecnologia proposta |
|---|---|
| Framework | NiceGUI |
| Grafici interattivi | ECharts |
| Diagrammi | Mermaid |
| Tabelle avanzate | AG Grid o componenti nativi equivalenti |
| Rendering documentale | Jinja2 e renderer Markdown sicuro |
| Export grafi | Graphviz |
| Watcher | Watchdog o polling revisioni |
| Accesso ai dati | Python service layer |

Verificare le API effettive e la compatibilità delle versioni scelte durante l'implementazione. Nessuna di queste librerie accessorie è un requisito obbligatorio a eccezione di NiceGUI per il frontend.

---

<a id="20-esempi-end-to-end"></a>
## 20. Esempi end-to-end

### 20.1 Feature: aggiungere il divieto di accesso per utenti disattivati

**Obiettivo:** un utente disattivato non può leggere alcuna risorsa, anche se amministratore. Il contratto attuale è protetto.

1. L'agente esegue `spec guide`, seleziona il workflow feature e avvia il task.
2. Recupera spec esistente, policy, modelli Lean, test e simboli collegati tramite `spec context` e `spec impact`.
3. Se la nuova regola modifica una specifica `approval_required`, chiede all'utente prima di modificare. Se l'utente nega, cerca un percorso compatibile o segnala l'impossibilità di soddisfare la richiesta senza alterare il vincolo.
4. Scrive la nuova specifica e il modello Lean, con teoremi di comportamento positivo e negativo. Una definizione sbagliata non permette di dimostrare la proprietà richiesta.
5. Esegue `spec run`: la libreria esegue sempre i test applicativi. Se la nuova proprietà non è ancora implementata, possono emergere mismatch o fallimenti attesi dal workflow.
6. L'agente implementa test di regressione e, quando disponibile, confronto esaustivo sulle otto combinazioni booleane; poi implementa il codice leggendo entrambe le rappresentazioni.
7. Aggiorna il binding candidato se il simbolo è cambiato. Non modifica manualmente il fingerprint verificato.
8. Esegue di nuovo `spec run`. Se il codice contiene `active and owner or admin`, ottiene un controesempio, per esempio `(false, true, false)`.
9. Corregge in `active and (admin or owner)`, riesegue verifiche e completa la review.
10. Esegue la verifica finale prevista dal workflow. Il compilatore registra i nuovi fingerprint soltanto se tutti i controlli richiesti passano e lo snapshot è coerente.
11. Il task passa a completato; dashboard e documentazione mostrano la nuova conoscenza, gli esiti e la revisione verificata.

```bash
spec guide
spec workflow start feature --task "Deny inactive users access"
spec context --symbol auth.can_read --stage specification
spec impact --symbol auth.can_read
# L'agente chiede il consenso se necessario; modifica spec e Lean.
spec node update S042 --file patch.json
spec run
# Risultato atteso: fallimento o invalidazione fino all'allineamento.
# L'agente scrive test, implementa codice e aggiorna binding candidato.
spec bind S042 --symbol auth.can_read --path src/auth.py
spec run
# Review e correzioni, secondo workflow.
spec run
spec workflow status --task T012
```

Le transizioni `workflow next` vengono richieste a ogni fase secondo la definizione del workflow; sono omesse nel frammento per evidenziare il ciclo di compilazione.

### 20.2 Bugfix senza modifica dei requisiti

Un prelievo con saldo sufficiente viene erroneamente rifiutato. La spec e il modello formalizzato sono corretti e protetti. L'agente recupera contesto, riproduce il bug, aggiunge un test di regressione, corregge soltanto il codice, esegue `spec run` e aggiorna lo stato verificato attraverso il compilatore. Non deve chiedere autorizzazione per correggere l'implementazione se non modifica il requisito protetto o altri elementi per cui è richiesta autorizzazione.

### 20.3 Refactoring e dipendenza indiretta

Una funzione di calcolo delle imposte viene spostata in un modulo diverso. Il binding del simbolo può risultare non risolvibile, anche se il comportamento atteso è invariato. L'agente aggiorna il riferimento candidato e lascia che il compilatore verifichi nuovo simbolo, dipendenze e test. Se in seguito cambia una costante da cui dipende il calcolo, il fingerprint composito invalida le evidenze interessate. L'impact analysis segnala anche le spec dipendenti non direttamente modificate.

### 20.4 Nuova sessione o cambio agente

Un agente interrompe il task durante l'implementazione. Una nuova sessione esegue `spec guide`, seleziona `spec workflow resume T012` e recupera fase, obiettivo, spec coinvolte, istruzioni, risultati dell'ultima run e attività pendenti. Non deve dipendere dal transcript della prima sessione. Prima di fidarsi delle evidenze, verifica che si applichino allo snapshot attuale.

### 20.5 Consultazione umana

L'utente avvia `spec dashboard`, apre il task attivo, osserva la fase, esplora la spec collegata, controlla il teorema Lean e il risultato di conformità, poi esporta un report Markdown del dominio. Tutti i dati derivano dalle stesse fonti interrogate dall'agente. Non è necessario mantenere un documento manuale separato per mostrare il progresso o la logica del software.

---
<a id="21-stack-e-struttura-della-repository"></a>
## 21. Stack e struttura della repository

### 21.1 Stack tecnologico

| Area | Tecnologia | Stato della scelta |
|---|---|---|
| Core | Python | [R] Definita |
| CLI | Typer | [R] Definita |
| Formalizzazione | Lean 4 | [R] Definita |
| Frontend | NiceGUI | [R] Definita |
| Modelli dati | Pydantic | [P] Candidata |
| Serializzazione | JSON canonico / orjson | [P] Da validare |
| Storage e indici | File versionati + SQLite | [P] Da validare |
| Ricerca lessicale | SQLite FTS5 | [P] Candidata |
| Ricerca vettoriale | sqlite-vec / embeddings locali | [P] Opzionale, successiva |
| Grafo in memoria | NetworkX o implementazione minimale | [P] Candidata |
| Parser Python | ast / LibCST | [P] Candidati |
| Adapter multilinguaggio | Tree-sitter e strumenti specifici per linguaggio | [P] Successivi |
| Hash | SHA-256, canonicalizzazione versionata | [P] Candidato |
| Build Lean | Lake | [P] Integrazione naturale |
| Libreria matematica | Mathlib | [P] Opzionale secondo progetto |
| Test | pytest | [P] Default per Python |
| Property-based testing | Hypothesis | [P] Candidato |
| Contratti runtime | icontract o checker dedicati | [P] Opzionale |
| Documentazione | Jinja2, Markdown, HTML | [P] Candidati |
| Grafi | Mermaid, ECharts, Graphviz | [P] Candidati |
| Package management | uv, pyproject.toml | [P] Candidati |
| Versionamento | Git | [P] Base di lavoro proposta |
| CI | GitHub Actions o runner compatibile | [P] Integrazione proposta |
| MCP | Adapter opzionale delle API | [P] Successivo alla CLI |

Le versioni delle dipendenze devono essere determinate al momento dell'implementazione e fissate tramite un meccanismo riproducibile. Non imporre tutte le librerie candidate come dipendenze obbligatorie del core.

### 21.2 Struttura della libreria

```text
GroundControl/
├── pyproject.toml
├── README.md
├── AGENTS.md
├── src/
│   └── groundcontrol/
│       ├── cli/
│       │   ├── app.py
│       │   ├── output.py
│       │   └── commands/
│       ├── services/
│       │   ├── specifications.py
│       │   ├── compilation.py
│       │   ├── workflows.py
│       │   └── context.py
│       ├── ir/
│       │   ├── nodes.py
│       │   ├── edges.py
│       │   ├── revisions.py
│       │   └── schema.py
│       ├── storage/
│       │   ├── repository.py
│       │   ├── canonical.py
│       │   ├── transactions.py
│       │   ├── migrations.py
│       │   └── index.py
│       ├── graph/
│       │   ├── hierarchy.py
│       │   ├── traversal.py
│       │   └── impact.py
│       ├── specifications/
│       ├── governance/
│       │   ├── policies.py
│       │   ├── resolver.py
│       │   └── warnings.py
│       ├── instructions/
│       │   ├── models.py
│       │   └── resolver.py
│       ├── workflow/
│       │   ├── definitions.py
│       │   ├── state.py
│       │   ├── transitions.py
│       │   └── checkpoints.py
│       ├── context/
│       │   ├── assembler.py
│       │   ├── priorities.py
│       │   └── budget.py
│       ├── retrieval/
│       │   ├── structured.py
│       │   ├── fulltext.py
│       │   └── semantic.py
│       ├── binding/
│       │   ├── symbols.py
│       │   ├── fingerprint.py
│       │   ├── dependencies.py
│       │   └── lockfile.py
│       ├── compiler/
│       │   ├── planner.py
│       │   ├── resolver.py
│       │   ├── validator.py
│       │   ├── scheduler.py
│       │   └── diagnostics.py
│       ├── verification/
│       │   ├── lean/
│       │   ├── testing/
│       │   ├── conformance/
│       │   └── evidence.py
│       ├── adapters/
│       │   ├── python/
│       │   └── external_runner/
│       ├── rendering/
│       │   ├── documents.py
│       │   ├── graphs.py
│       │   └── templates/
│       └── dashboard/
│           ├── app.py
│           ├── layout.py
│           ├── components/
│           └── pages/
│               ├── overview.py
│               ├── knowledge.py
│               ├── specifications.py
│               ├── lean.py
│               ├── bindings.py
│               ├── workflows.py
│               ├── instructions.py
│               ├── verification.py
│               └── search.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── fixtures/
│   └── e2e/
├── examples/
│   ├── authorization/
│   ├── wallet/
│   ├── order_state_machine/
│   └── sorting/
└── benchmarks/
```

La struttura rappresenta una separazione di responsabilità, non l'obbligo di creare directory vuote in anticipo. Per l'MVP raggruppare componenti semplici finché la complessità non richiede moduli separati. Evitare architetture con numerosi livelli astratti privi di utilità immediata.

### 21.3 Struttura di un progetto utilizzatore

```text
my-project/
├── AGENTS.md                 # bootstrap minimo
├── .spec/
│   ├── config.json           # configurazione del progetto
│   ├── nodes/                # conoscenza autorevole
│   ├── edges/                # relazioni autorevoli
│   ├── instructions/         # istruzioni e preferenze
│   ├── workflows/            # definizioni di processo
│   ├── tasks/                # checkpoint, secondo configurazione
│   ├── spec.lock             # ultima configurazione verificata
│   ├── runs/                 # storico locale / esportabile
│   └── cache/
│       └── index.db          # indice ricostruibile
├── formal/
│   ├── lean-toolchain
│   ├── lakefile.toml         # o lakefile.lean
│   ├── lake-manifest.json
│   └── Models/
├── src/
├── tests/
├── docs/
│   └── generated/            # viste umane rigenerabili
└── .github/
    └── workflows/
        └── verify.yml
```

I percorsi sono configurabili. Non tutti i progetti hanno necessariamente `src/`, `tests/` o una directory Lean. Non sovrascrivere codice, configurazioni o struttura esistenti durante `spec init`. Rendere esplicito il comportamento su repository annidate o monorepo. Gli indici e altri artefatti temporanei devono essere esclusi dal versionamento predefinito.

---

<a id="22-qualita-sicurezza-e-requisiti-non-funzionali"></a>
## 22. Qualità, sicurezza e requisiti non funzionali

### 22.1 Prestazioni e scalabilità

Le query puntuali e strutturate devono essere efficienti su progetti grandi. Evitare lettura e parsing integrale di tutti i record per ogni invocazione CLI; gli indici sono derivati e aggiornabili incrementalmente. Il grafo deve consentire traversali limitate, reverse lookup, paginazione e analisi mirata. I modelli Lean possono essere compilati incrementando la build dove affidabile. I test applicativi, tuttavia, devono essere eseguiti a ogni `spec run`.

Non definire soglie di latenza numeriche arbitrarie senza un benchmark di riferimento. Misurare tempo di inizializzazione, tempo di query, costo di aggiornamento dell'indice, durata della build Lean, costo della suite e numero di chiamate CLI per task. La UI deve restare responsiva durante le operazioni lunghe.

### 22.2 Affidabilità e recupero

L'interruzione di una scrittura o run non deve produrre evidenze correnti non valide. Usare journal o transazioni ove necessari, lockfile atomico, rilevamento dei run incompleti e diagnostica recuperabile. Indici corrotti devono poter essere ricostruiti senza perdere le fonti autorevoli. Gli ID e le revisioni devono consentire gestione di merge e riferimenti mancanti. Documentare una procedura di recovery per file o record incompatibili.

### 22.3 Sicurezza di esecuzione

`spec run` esegue codice del progetto, test, configurazioni e Lean. Questi elementi possono contenere codice arbitrario e non devono essere eseguiti in repository non fidate senza precauzioni. Il tool deve documentare il proprio trust model e non presentare la governance advisory come sandbox.

[P] Usare subprocessi con argomenti strutturati, timeouts, gestione del gruppo di processi, environment esplicito, directory di lavoro validata e limiti di output. Le operazioni su percorsi devono prevenire accesso involontario fuori dal progetto, inclusi symlink e traversal, salvo configurazioni esplicite. Un eventuale sandbox in CI o container è una protezione ulteriore, non implicita nel core.

### 22.4 Dashboard e contenuti non fidati

Il server deve essere locale per impostazione predefinita. Il rendering HTML e Markdown deve evitare script o markup pericoloso proveniente da spec, log, sorgenti e risultati di ricerca. Validare input UI e limitare accesso ai file. Non esporre indiscriminatamente variabili d'ambiente, credenziali, segreti del progetto, log completi o controesempi con dati sensibili. Per accesso remoto servirebbero autenticazione, autorizzazione, protezioni HTTP e un modello multiutente separato, non previsto dai requisiti iniziali.

### 22.5 Prompt injection e istruzioni nel progetto

Poiché la libreria espone contenuto a LLM, è importante distinguere metadati, dati di dominio, istruzioni approvate dal progetto e testo proveniente da fonti non fidate. Un risultato semantico, una stringa in codice o un messaggio di test non deve essere promosso automaticamente a istruzione autorevole. Fornire provenienza, tipo e priorità dei record, e non usare testo arbitrario dei record per costruire comandi shell.

### 22.6 Riproducibilità e privacy

Le evidenze devono indicare versioni di toolchain e configurazione pertinente, seed dove disponibile, snapshot osservato e metodo di verifica. I log non devono includere più dati del necessario. L'indice semantico è locale per impostazione predefinita; eventuali provider esterni devono essere espliciti. Il prodotto non deve richiedere accesso a chat o cronologie degli agenti per funzionare.

### 22.7 Compatibilità

Definire versioni Python e Lean supportate durante lo sviluppo; versionare schema dei dati e contratto CLI. Testare le piattaforme target, inclusi comportamento di path, subprocessi e apertura della dashboard. Gestire in modo chiaro dipendenze opzionali mancanti: l'assenza di NiceGUI non deve impedire `spec guide` o `spec query`; l'assenza di Lean deve causare un risultato non riuscito soltanto se la verifica formale è richiesta, senza saltare i test applicativi.

---

<a id="23-strategia-di-test-della-libreria-e-benchmark"></a>
## 23. Strategia di test della libreria e benchmark

### 23.1 Test della libreria

| Livello | Casi minimi |
|---|---|
| Unit | Validazione IR, canonicalizzazione, ID, policy effettive, hash, stati diagnostici, budget |
| Graph | Traversali inverse, cicli leciti, gerarchia ciclica rifiutata, dipendenze transitive, sottografi |
| Storage | CRUD, transazioni, conflitti, migrazioni, crash recovery, ricostruzione indice |
| CLI | JSON valido, stdout/stderr separati, exit code, input da file/stdin, dry-run, batch |
| Binding | Rename, simbolo mancante, spaziatura, cambi di firma, modifica globale, dipendenze cicliche |
| Lean | Build valida, build fallita, teorema mancante, prova incompleta, dipendenza transitiva da assioma non consentito |
| Test runner | Successo, fallimento, suite vuota, timeout, runner mancante, raccolta fallita |
| Compiler | Tutti i test avviati anche con errori spec/Lean, invalidazione, registrazione atomica, snapshot cambiato |
| Governance | Update protetto riuscito con warning, ereditarietà, rilassamento policy segnalato, modifica diretta rilevata |
| Workflow | Start, current idempotente, next, cicli, gate, back, resume, isolamento task, revisioni |
| Context | Recupero obbligatorio deterministico, filtri, budget insufficiente, ricerca semantica opzionale |
| Rendering | Viste coerenti con snapshot, assenza di dati inventati, escaping contenuti |
| Dashboard | Avvio, navigazione, query, reattività, separazione stato corrente/storico, stessa logica della CLI |
| E2E | Feature con modello Lean e bug Python, correzione, run finale e report |

Un test di accettazione prioritario deve introdurre un errore nella specifica o in Lean e verificare, con una suite applicativa strumentata, che il runner venga comunque invocato. Un secondo test prioritario deve modificare una spec protetta e verificare contemporaneamente che la modifica venga salvata, che il warning sia emesso e che la governance non cambi da sola l'exit code.

### 23.2 Dogfooding

Una volta disponibile un nucleo funzionante, utilizzare GroundControl per sviluppare la propria repository: descrivere i requisiti della libreria, collegare i simboli del core, formalizzare in Lean componenti logici ragionevoli (per esempio proprietà del grafo o delle transizioni), definire workflow e istruzioni, verificare tramite `spec run` e osservare la dashboard. Questo non deve diventare un requisito circolare prima di avere un tool utilizzabile.

### 23.3 Casi di studio

| Progetto | Obiettivo sperimentale |
|---|---|
| Authorization / RBAC | Regole booleane, priorità, negazioni, dominio finito ed enumerazione esaustiva |
| Wallet / contabilità | Aritmetica intera, invarianti di saldo, errori, transizioni e dipendenze |
| Ordini / macchina a stati | Transizioni consentite, irreversibilità, precondizioni e invarianti globali |
| Ordinamento | Proprietà algoritmiche, permutazione, ordine, casi limite e input generati |

I casi di studio devono includere bug inseriti intenzionalmente: priorità amministratore errata, importo negativo accettato, stato terminale riaperto, perdita o duplicazione di un elemento in un algoritmo. Includere anche bug che il modello non copre (es. un errore di integrazione database) per misurare i limiti e non soltanto i successi.

### 23.4 Valutazione comparativa

Confrontare, con task e criteri di successo comparabili, almeno quattro configurazioni: documentazione tradizionale; sviluppo spec-driven senza tool; GroundControl con IR e retrieval senza Lean; GroundControl con formalizzazione e conformità. Un'ulteriore configurazione può aggiungere workflow e istruzioni persistenti per isolare il loro contributo.

Metriche suggerite:

- Token di input/output e contesto recuperato per task.
- Numero di chiamate CLI e tempo effettivo di completamento.
- Task completati correttamente secondo una suite esterna non modificabile dall'agente durante il confronto.
- Regressioni, bug logici, violazioni degli invarianti e mismatch modello-codice.
- Recall dei vincoli obbligatori recuperati dal context engine e quantità di informazioni inutili.
- Costo di scrittura e manutenzione delle spec, dei modelli, delle prove e degli harness.
- Numero di iterazioni della compilazione, tempi di build e tempi di test.
- Capacità di riprendere un task con un agente o una sessione differente.
- Aderenza osservata al protocollo di governance, inclusa richiesta di autorizzazione prima della modifica.

Controllare modello LLM, budget, task, accesso agli strumenti, toolchain e condizioni di esecuzione. Ripetere i task perché gli agenti possono essere non deterministici. Non utilizzare la percentuale di prove Lean come proxy di bug evitati. I risultati devono poter mostrare anche che il sistema non è conveniente per certe attività.

---

<a id="24-roadmap-e-perimetro-mvp"></a>
## 24. Roadmap e perimetro MVP

La roadmap proposta è organizzata per vertical slice, così da dimostrare rapidamente il ciclo centrale senza costruire prima un'infrastruttura completa. Le fasi non indicano stime di durata né impegni temporali.

### Fase 0 — Contratti e prototipo Lean

- Definire schema minimo di spec, binding, evidenza, policy e configurazione.
- Definire semantica di `spec run`, stati, exit code e revisione verificata.
- Scegliere toolchain Python, Lean e un esempio eseguibile di autorizzazione.
- Prototipare build Lean, riferimento a un teorema, assiomi e confronto di un dominio finito.
- Dimostrare che il risultato distingue proof success e mismatch del codice.

**Risultato:** validazione anticipata della fattibilità del nucleo differenziante. Non sviluppare transpiler o DSL formale.

### Fase 1 — Core machine-first

- Python package con CLI Typer e modelli tipizzati.
- Storage iniziale, ID, revisioni, CRUD, relazioni, query strutturate.
- Gerarchia, validazione, governance `mutable`/`approval_required` con warning.
- `spec init`, `spec guide`, `spec get`, `spec query`, `spec node`, `spec edge`, `spec schema`.
- Bootstrap minimale e test della serializzazione machine-first.

**Risultato:** l'agente può creare e consultare una conoscenza strutturata senza documentazione manuale lunga.

### Fase 2 — Binding e compilatore verticale

- Adapter Python per funzioni/classi/metodi e fingerprint conservativi.
- Collegamenti candidati, invalidazione, `spec.lock`, storico essenziale.
- Runner pytest configurabile e aggregazione di tutti i risultati.
- Build Lean, controllo proprietà richieste e assiomi, harness di conformità semplice.
- `spec bind`, `spec run`, `spec status`, `spec impact` di base.

**Risultato:** caso end-to-end con spec/Lean, codice errato, run fallito con test eseguiti, correzione, nuova run positiva e lockfile aggiornato.

### Fase 3 — Istruzioni, workflow e contesto

- Instruction Engine con scope, priorità e governance.
- Workflow configurabili con guida iniziale, fasi, transizioni condizionali, cicli e checkpoint.
- `spec workflow start/current/next/status/resume`.
- Context Engine deterministico con riferimenti, proiezioni e budget.
- Ricerca testuale FTS5 e recupero relazionale.

**Risultato:** l'agente può riprendere e svolgere un task seguendo istruzioni progressivamente recuperate, anche in una nuova sessione.

### Fase 4 — Rendering e dashboard NiceGUI

- Rendering Markdown/HTML e almeno un diagramma di relazioni.
- Dashboard locale NiceGUI installabile opzionalmente.
- Overview, ricerca, dettaglio spec, visualizzazione grafo, stato run, stato workflow e riferimenti Lean.
- Aggiornamento automatico e indicazione di snapshot corrente.

**Risultato:** l'utente può esplorare la stessa conoscenza utilizzata dall'agente senza leggere la rappresentazione primaria.

### Fase 5 — Raffinamenti ed estensioni

- Fingerprint granulari più accurati, dipendenze transitive, componenti fortemente connesse.
- Adapter Lean più strutturato, estrazione di dichiarazioni e proiezioni delle prove.
- Property-based e differential testing più avanzati.
- Ricerca semantica locale e ranking ibrido, benchmark dei token.
- Editing dashboard, diff avanzati, export SVG/PDF, profili di istruzioni riusabili.
- Adapter per altri linguaggi, possibile MCP, integrazione CI e prestazioni su grandi repository.

### 24.1 Confine dell'MVP completo

L'MVP del progetto nel suo insieme non è soltanto una CLI CRUD. Deve dimostrare almeno: conoscenza machine-first; binding a codice Python; modello Lean scritto dall'agente; prova obbligatoria controllata; suite applicativa sempre eseguita; warning advisory; workflow personalizzabile e riprendibile; istruzioni recuperabili; rendering umano; dashboard NiceGUI di consultazione. La ricerca semantica avanzata, l'editing visuale, l'analisi esaustiva delle dipendenze dinamiche e la verifica formale completa dell'implementazione possono essere rinviati.

---

<a id="25-registro-delle-decisioni-e-criticita"></a>
## 25. Registro delle decisioni e criticità

### 25.1 Decisioni definite nella discussione

| ID | Decisione |
|---|---|
| DEC-01 | Implementare la libreria in Python e la CLI con Typer. |
| DEC-02 | Ottimizzare dati e interfaccia primaria per gli LLM, non per la lettura umana. |
| DEC-03 | Generare documenti, testo e grafici per esseri umani tramite appositi comandi e frontend. |
| DEC-04 | Collegare le spec foglia a entità concrete del codice mediante hash o meccanismi equivalenti da validare. |
| DEC-05 | Lean 4 rappresenta la logica formale; l'LLM scrive spec e Lean, poi implementa il codice consultando entrambe. |
| DEC-06 | Nessun transpiler automatico Python ↔ Lean; astrazione minima ragionevole. |
| DEC-07 | `spec run` esegue sempre i test del codice, oltre agli altri controlli, anche se questi falliscono. |
| DEC-08 | Governance per specifiche modificabili e specifiche modificabili previa autorizzazione; nessun enforcement tecnico di tale autorizzazione. |
| DEC-09 | Workflow definibili da utente e agente; guida iniziale e recupero progressivo delle fasi in base allo stato. |
| DEC-10 | Istruzioni, best practice e preferenze interrogabili come alternativa a lunghi AGENTS.md. |
| DEC-11 | Frontend NiceGUI per grafici, testo, ricerca e altre funzionalità destinate agli umani. |

### 25.2 Proposte e questioni ancora aperte

| ID | Questione | Direzione iniziale suggerita |
|---|---|---|
| OPEN-01 | Nome del binario CLI | Prodotto definito come `GroundControl`; verificare nome del binario (`spec`, `gc` o `groundcontrol`) ed eventuali collisioni |
| OPEN-02 | Fonte autorevole e formato machine-first | JSON canonico granulare + indice SQLite; confrontare alternative |
| OPEN-03 | Modello degli ID e schema evolutivo | Identificatori stabili, revisioni e migrazioni |
| OPEN-04 | Copertura delle funzioni helper e classi | Perimetro configurabile, evitare spec artificiali |
| OPEN-05 | Fingerprint e dipendenze indirette | AST + hash conservativi, raffinare dopo esperimenti |
| OPEN-06 | Strategia lockfile ed evidenze condivise | Registrazione a verifica riuscita; riproducibilità e CI |
| OPEN-07 | Controllo granulare Lean | Verificare moduli, proprietà, assiomi e dipendenze via adapter |
| OPEN-08 | Politica di assiomi ammessi | Allowlist esplicita e versionata |
| OPEN-09 | Tecnica di conformità | Test di proprietà e confronto eseguibile dove ragionevole |
| OPEN-10 | Come valutare la qualità del modello Lean | Proprietà richieste, casi positivi, assunzioni esplicite, review |
| OPEN-11 | Policy default ed ereditarietà | Default configurabile, precedenza conservativa; override sensibili |
| OPEN-12 | Livello `immutable` | Opzionale, mantenere advisory |
| OPEN-13 | Predicati e gate del workflow | Schema dichiarativo limitato e verificabile |
| OPEN-14 | Storage dei task e concorrenza | Isolamento per task/worktree, checkpoint esportabili |
| OPEN-15 | Embedding e ranking | Opzionali e locali; misurare beneficio rispetto a query strutturate |
| OPEN-16 | Budget token | Tokenizer configurabile o stima dichiarata |
| OPEN-17 | Portata iniziale della dashboard | Prevalentemente read-only; editing successivo |
| OPEN-18 | Toolchain e dipendenze accessorie | Validare e fissare versioni al momento dell'implementazione |
| OPEN-19 | Distribuzione e licenza | Da scegliere esplicitamente; non decise nella discussione |
| OPEN-20 | Integrazione multi-linguaggio / MCP | Estensioni successive, non prerequisiti |

### 25.3 Registro dei rischi

| Rischio | Impatto | Mitigazione e limite residuo |
|---|---|---|
| Modello Lean corretto ma requisito sbagliato | Alto | Review, casi positivi/negativi, governance; nessuna prova automatica dell'intenzione naturale |
| Codice non conforme al modello | Alto | Contratti e differential testing; restano input e comportamenti non osservati |
| Teorema vacuo o troppo debole | Alto | Proprietà esplicite, soddisfacibilità ove possibile, review |
| Prove incomplete o assiomi impropri | Alto | Controllo assiomi transitivi e politica Lean; trust model dichiarato |
| Modifica opportunistica di spec/test | Alto | Warning, diff, istruzioni e supervisione; nessuna enforcement governance |
| Hash ingannevolmente preciso | Alto | Dipendenze conservative, coverage dichiarata, verifica sempre distinta |
| Risultati associati a snapshot diversi | Alto | Isolamento, fingerprint prima/dopo, aggiornamenti atomici |
| Spec e indici divergenti | Medio-alto | Fonte autorevole, revisione dell'indice, rebuild e fallback |
| Costo eccessivo di formalizzazione | Medio-alto | Formalizzazione selettiva e concreta, riuso, benchmark |
| Workflow eccessivamente burocratico | Medio-alto | Fasi personalizzabili, batch, profili semplici per task minori |
| Istruzioni e contesto troppo lunghi | Medio | Progressive disclosure, proiezioni, budget e priorità |
| Retrieval omette vincolo essenziale | Alto | Recupero deterministico obbligatorio, segnalazione budget insufficiente |
| Dashboard con dati incoerenti | Medio | Service layer unico, snapshot e stato stale esplicito |
| Esecuzione di repository non fidate | Alto | Trust model, sandbox esterna, timeout e isolamento |
| Overengineering del core | Medio-alto | Vertical slice, moduli solo quando necessari, non costruire transpiler/DSL |

---

<a id="26-matrice-dei-requisiti-e-criteri-di-accettazione"></a>
## 26. Matrice dei requisiti e criteri di accettazione

Gli identificativi seguenti possono costituire il backlog iniziale delle specifiche del progetto stesso. I criteri sono proposti per rendere verificabili i requisiti, non attestazioni che siano già soddisfatti.

| ID | Requisito | Criterio di accettazione minimo | Sezione |
|---|---|---|---|
| CLI-01 | CLI Python/Typer machine-first | Comandi invocabili senza UI, output strutturato parsabile | 17 |
| CLI-02 | Bootstrap iniziale | `spec guide` restituisce protocollo, regole e comandi senza tutta la documentazione | 14, 17 |
| CLI-03 | Modifica automatizzabile | Un agente crea e aggiorna spec/relazioni tramite input strutturato | 5, 17 |
| IR-01 | Conoscenza atomica tipizzata | Record con ID stabile, kind, schema e revisione | 5 |
| IR-02 | Gerarchia | Il sistema rappresenta decomposizione e rifiuta cicli gerarchici invalidi | 7 |
| IR-03 | Relazioni trasversali | Query recupera dipendenze, vincoli e artefatti collegati | 7 |
| IR-04 | Persistenza autorevole | Indici ricostruiti senza perdita dei record | 6 |
| RET-01 | Ricerca esatta e strutturata | ID, simboli, kind, scope e policy recuperabili deterministicamente | 16 |
| RET-02 | Ricerca testuale | Query per termini restituisce record pertinenti e riferimenti | 16 |
| RET-03 | Ricerca semantica desiderata | Backend opzionale consente query per significato, con confronto qualitativo/quantitativo | 16 |
| CTX-01 | Recupero selettivo | Contesto limitato alla fase e ai target richiesti | 16 |
| CTX-02 | Vincoli obbligatori | Nessun vincolo obbligatorio omesso silenziosamente per ranking o budget | 16 |
| BIND-01 | Binding foglia/simbolo | Una spec può essere legata a funzione, classe o metodo risolvibile | 8 |
| BIND-02 | Rilevamento cambiamenti | Modifica a una funzione vincolata invalida la precedente evidenza | 8 |
| BIND-03 | Dipendenze | Modifica a dipendenza nota propaga l'invalidazione; limiti dichiarati | 8 |
| BIND-04 | Revisione verificata | Nuovo fingerprint corrente registrato solo dopo controlli richiesti passati | 8, 11 |
| BIND-05 | Simboli mancanti | Rename/rimozione non risolti producono diagnostica specifica | 8 |
| FORM-01 | Lean scritto dall'agente | Spec e file Lean separati e collegabili, senza transpiler automatico | 9 |
| FORM-02 | Controllo prove | Build fallita o proprietà obbligatoria assente/incompleta non passa | 9 |
| FORM-03 | Assiomi | Dipendenza da `sorryAx` o assioma non ammesso rilevata secondo policy | 9 |
| FORM-04 | Formalizzazione selettiva | Spec non formalizzabile può esistere con stato esplicito se policy lo consente | 9 |
| FORM-05 | Contesto per implementare | L'agente può recuperare definizioni Lean ed enunciati pertinenti | 9, 16 |
| CONF-01 | Evidenza di aderenza | Harness rileva un mismatch noto tra modello e codice | 10 |
| CONF-02 | Garanzie distinte | Output distingue prova del modello, conformità testata e prova dell'implementazione | 10 |
| RUN-01 | Compilazione unificata | `spec run` raccoglie struttura, binding, Lean, conformità e test | 11 |
| RUN-02 | Test sempre | Errore nella IR o Lean non impedisce il tentativo di esecuzione della suite applicativa | 11, 12 |
| RUN-03 | Diagnostica | Controesempio, target e codici stabili disponibili all'agente | 11 |
| RUN-04 | Gestione snapshot | Run con snapshot cambiato non registra nuovo stato verificato | 12 |
| RUN-05 | Storico | Ultima run, ultima riuscita e stato attuale consultabili separatamente | 12 |
| GOV-01 | Modificabilità | Supporto almeno a `mutable` e `approval_required` | 13 |
| GOV-02 | Ereditarietà | Query restituisce policy effettiva e origine | 13 |
| GOV-03 | Non enforcement | Modifica protetta valida viene salvata con warning senza rifiuto per autorizzazione | 13 |
| GOV-04 | Richiesta preventiva | Guida e contesto istruiscono chiaramente l'agente a chiedere prima | 13, 14 |
| GOV-05 | Protezione della semantica | Modifica di policy o artefatto formale associato può essere segnalata | 13 |
| INS-01 | Best practice persistenti | Utente/agente creano e interrogano istruzioni per scope e fase | 14 |
| INS-02 | Bootstrap AGENTS | Init può generare un riferimento breve senza distruggere file esistenti | 14 |
| WF-01 | Workflow personalizzati | Definizione di fasi e transizioni non hardcoded nel core | 15 |
| WF-02 | Guida progressiva | `current` ritorna istruzioni della fase senza avanzare | 15 |
| WF-03 | Cicli | Fallimento verifica può rinviare a implementazione o formalizzazione | 15 |
| WF-04 | Ripresa | Nuovo agente recupera task, fase, obiettivo e riferimenti senza cronologia chat | 15 |
| WF-05 | Gate e attestazioni | Controllo automatico e dichiarazione dell'agente sono distinguibili | 15 |
| REN-01 | Documentazione derivata | Un comando genera testo umano dallo snapshot della IR | 18 |
| REN-02 | Grafici derivati | Un comando esporta almeno un grafo di dipendenze o workflow | 18 |
| UI-01 | NiceGUI | Dashboard avviabile localmente tramite comando | 19 |
| UI-02 | Ricerca e osservazione | Utente ricerca, esplora testo, grafi, spec, workflow e verifiche | 19 |
| UI-03 | Base dati condivisa | Una modifica CLI appare nella dashboard senza duplicare le fonti | 19 |
| UI-04 | Separazione del core | CLI funziona anche senza dipendenza NiceGUI | 19 |
| UI-05 | Stato fedele | Run storica positiva non nasconde modifiche non verificate | 19 |
| ARCH-01 | Indipendenza dall'agente | Core operativo senza SDK/API di LLM generativi | 4, 17 |
| ARCH-02 | Estensibilità | Runner e adapter di linguaggio hanno confini espliciti | 17, 21 |

### 26.1 Scenario di accettazione integrato principale

Un progetto campione definisce una spec protetta che vieta l'accesso a utenti disattivati e una funzione applicativa che viola il requisito. L'agente consulta `spec guide`, avvia un workflow personalizzato, recupera il contesto, scrive una definizione Lean con teorema richiesto, registra il binding ed esegue `spec run`. Il sistema mostra la prova Lean riuscita ma il mismatch applicativo e il test fallito, senza aggiornare lo stato verificato. L'agente corregge il codice senza indebolire la spec, ripete la run e completa la review. L'ultima verifica esegue ancora la suite applicativa e registra la revisione corrente. L'utente avvia NiceGUI, cerca la spec, visualizza il collegamento al modello e al codice, osserva lo storico della run fallita e di quella riuscita, e genera un report umano.

In una seconda variante l'agente modifica una specifica protetta senza passare dal dialogo con l'utente. Il sistema segnala la modifica ma non la blocca sulla base della governance. Questa variante dimostra il carattere dichiarativo del requisito: la libreria non può attestare che il dialogo di autorizzazione sia effettivamente avvenuto.

---

<a id="27-glossario"></a>
## 27. Glossario

| Termine | Definizione nel progetto |
|---|---|
| Spec | Unità strutturata di conoscenza sul comportamento desiderato, vincoli e contesto |
| Spec foglia | Specifica a granularità concreta, associabile a uno o più simboli del codice |
| IR | Rappresentazione intermedia semantica e machine-first della conoscenza |
| Knowledge Graph | Grafo tipizzato delle entità, relazioni e dipendenze |
| Binding | Collegamento candidato fra una specifica e una determinata entità applicativa |
| Fingerprint | Identificatore di contenuto o revisione calcolato con algoritmo versionato |
| Stale | Stato in cui l'evidenza storica non corrisponde più agli input correnti |
| Lockfile | Riepilogo derivato dei fingerprint e delle evidenze dell'ultima configurazione verificata |
| Lean | Linguaggio e dimostratore di teoremi usato per modelli, definizioni e prove |
| Modello formale | Rappresentazione della logica attesa entro assunzioni e scope dichiarati |
| Invariante | Proprietà che deve rimanere vera per stati/comportamenti specificati |
| Conformità | Corrispondenza tra comportamento implementato e comportamento richiesto/modellato, valutata secondo metodo esplicito |
| Differential testing | Confronto di modello e implementazione su input comuni |
| Evidence | Risultato osservato di un controllo, associato a uno snapshot e a una metodologia |
| Spec Compiler | Coordinatore deterministico delle verifiche e della diagnostica |
| Governance advisory | Indicazioni di modificabilità per l'agente, senza enforcement dell'autorizzazione |
| Instruction Engine | Servizio per preferenze, best practice, convenzioni e istruzioni contestuali |
| Workflow | Definizione configurabile delle fasi e transizioni del processo |
| Task | Istanza persistente di un workflow |
| Gate | Condizione oggettiva o dichiarativa per una transizione, distinta dalla governance |
| Context Engine | Servizio che recupera e combina le informazioni necessarie al task |
| Bootstrap | Guida minima che informa un agente dell'esistenza e dell'utilizzo della CLI |
| Rendering | Generazione di testo, diagrammi e report umani dalla conoscenza primaria |
| Dashboard | Frontend NiceGUI per consultazione, ricerca, navigazione e supervisione |

---

## Conclusione

GroundControl si propone come un'infrastruttura persistente per lo sviluppo software con agenti AI, capace di unificare conoscenza, correttezza, autorità e processo. La libreria conserva ciò che l'agente deve sapere; Lean rende esplicita e verificabile la logica formalizzabile; i binding e la compilazione collegano tale conoscenza alle revisioni concrete del codice; le politiche di governance indicano dove l'agente deve coinvolgere l'utente; il workflow scandisce il lavoro; le istruzioni persistenti evitano di ricominciare da zero a ogni sessione; la dashboard rende tutto questo osservabile agli esseri umani.

Il sistema deve mantenere una separazione fondamentale: **l'utente definisce le intenzioni, le preferenze e il processo; l'LLM progetta, formalizza e implementa; la libreria organizza, rende accessibile e verifica ciò che è oggettivamente verificabile.**

La specifica definitiva dovrà essere evoluta attraverso il prototipo e i benchmark, senza perdere le decisioni fondamentali: machine-first, formalizzazione manuale da parte dell'agente, nessun transpiler obbligatorio, test sempre eseguiti, governance non bloccante, workflow personalizzabili e frontend NiceGUI opzionale.
