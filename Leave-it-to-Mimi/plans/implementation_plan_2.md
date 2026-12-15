# Leave-it-to-Mimi Refactor Audit & Phased Implementation Plan

## Goal Description

Refactor **Leave-it-to-Mimi** into an organized, hygienic, repeatable, strictly **$0-budget** localization ecosystem for **Parallel Web AI** and **Local Agents** (with a clean extension seam for future local **Sugoi Translator**), designed for recurring `master_cdb_derived.db` game updates targeting `ImaterialC/PriconneRe-TL`:

1. Export all Mimi-managed files under `Text/MasterDB/`, drop `*_legacy` folder/file renaming completely, and keep all backups/archives strictly outside `PriconneRe-TL/src/` (under `D:\Leave-it-to-Mimi\data\archive\<run_id>\`).
2. Consolidate all true single-unit content (including unique unit-only `skill_action` regexes) into `Name_ID.txt` / `Name(Variant)_ID.txt` (no `#` in filenames; `//` comments only).
3. Hoist cross-unit and unowned keys to `1_Shared.txt` (no leading `_`), and convert verified repetitive structured patterns (e.g., `第１話`, episode titles) into safe XUAT regex rules.
4. Keep non-unit catalogs as one file per category with sibling record fields paired together in both exports and AI workpacks.
5. Remove paid/token API execution (`OpenAICompatBackend`, `--backend api`, API key/base/model config), keeping Parallel Web AI (`prepare`), Local Agent CLI (`agent-cli`), and a future local Sugoi Translator adapter seam.

### Verified Empirical Baseline

| Target | Verified State |
|---|---|
| `D:\Leave-it-to-Mimi` | `HEAD` is `b60dceb` (1 commit ahead of prompt's `b303b78`: added `Name(Variant)_#ID.txt` which must now drop `#`). 21/21 `pytest` tests pass. Local `data/mimi.db` has snapshot 1 (`game_version=10071800`, 76,954 active entries, 31,624 `SEEDED`), **0 managed files applied**, **0 archive runs** (clean slate in `PriconneRe-TL`). |
| `D:\Kyouka-Asset-Explorer-Beta\master_cdb_derived.db` | 34 tables, 76,954 extractable rows → **44,305** unique literal 4-form keys + **10,931** parameterized `skill_action` rows (**871** unique templates). 465 `unit_data` rows (409 in `10xxxx`–`19xxxx`, 25 in `40xxxx`, 31 in `9xxxxx`). |
| `C:\[Gacha]\PriconneRe-TL` | 1,819 active `.txt` files, 220,272 literal entries (213,660 unique 4-form keys; 3,394 identical dups; 2,867 conflicting dups), **2,676 regexes** (2,332 `r:`, 344 `sr:`), 0 `#set` directives, 2,700 `#` legacy comments. Ships `Kevga/XUnity.AutoTranslator` (`Tag=5.2.0`) with `EnableTranslationScoping=False`, `IgnoreWhitespaceInDialogue=True`, `CacheRegexLookups=False`, `HandleRichText=False`. |

---

## Audit Findings & Concrete Blockers

Every finding below was verified directly against `master_cdb_derived.db`, `C:\[Gacha]\PriconneRe-TL`, `Leave-it-to-Mimi`, and the actual C# source of `Kevga/XUnity.AutoTranslator` (`TextTranslationCache.cs`).

### 1. XUAT Runtime Load Order, Key Shadowing & Regex Double-Inversion

Directly verified in `Kevga/XUnity.AutoTranslator` `TextTranslationCache.cs`:
- **File load order (`L114-128`)**: `GetTranslationFiles()` loads `.zip` first, then `.txt` files in **descending alphabetical order (`Z → A`)** by full path (`OrderByDescending(IsZipped).ThenByDescending(FullName, OrdinalIgnoreCase)`).
- **Literal key overwrite (`L954`)**: `_translations[key] = value;` (**last-loaded = alphabetically earlier `A`-side wins**).
- **Exact duplicate regex string (`L888-895`)**: `!_registeredRegexes.Contains(regex.Original)` (**first-loaded = `Z`-side wins**; later duplicate is silently dropped!).
- **Overlapping non-identical regexes (`L1049`, `L1560`)**: Both `_defaultRegexes` (`r:`) and `_splitterRegexes` (`sr:`) are iterated **backwards** (`Count - 1` down to `0`), so **later-loaded (`A`-side) files and bottom lines within a file evaluate FIRST**.
- **Lookup priority (`L1087-1600`)**: Exact 4-form literal match **always beats** `r:` and `sr:`. `r:` matches against raw `TemplatedOriginal_Text` (uncollapsed `\n`), NOT internally trimmed text.

```mermaid
flowchart LR
    subgraph LoadOrder["XUAT File Load Order (Z -> A)"]
        Z["World names.txt / Story/ / Status.txt (N-Z)"] --> M["MasterDB/ (M)"]
        M --> MUnit["MasterDB/Units/*.txt or A-Z"]
        MUnit --> MShared["MasterDB/1_Shared.txt (1)"]
        MShared --> AL["Character/ / GuildHouse/ / Home Screen/ / Item/ (A-L)"]
    end
    AL -. "Wins literal keys & non-identical regexes" .-> M
    Z -. "Blocks IDENTICAL regex.Original string" .-> M
```

| Concrete Blocker | Empirical Impact | Mitigation |
|---|---|---|
| **B1.1 `A–L` folders shadow `Text/MasterDB/`** | 14,500+ line hits of DB keys currently live in `Character/` (4,880), `GuildHouse/` (3,857), `Home Screen/` (3,061), `Item/` (1,469), `Event/` (1,034), `Ex Equip/` (610), `Enemy/` (323), `Caravan/` (150), `Album/` (145) — ALL sort before `MasterDB/` (`M`) and **will silently override `Text/MasterDB/`** unless archived. | Keep archive-first duplicate line cleanup across all unmanaged `Text/` files (outside `PriconneRe-TL/src/`), defaulting to ON on `--apply`. When `--no-archive-duplicates` is used, print an explicit **Shadowing Risk Warning** listing exact counts in `A–L` files. |
| **B1.2 `1_Shared.txt` loads AFTER unit files inside `MasterDB/`** | Because `1` < `A–Z`, `1_Shared.txt` loads LAST inside `MasterDB/`. Its regexes evaluate **before** unit-specific regexes in reverse scan. | Enforce a hard pre-export **Regex Disjointness Gate**: verify no regex in `1_Shared.txt` matches any sample string belonging to a unit-only regex. Within each file, sort regexes **general → specific (top → bottom)** so XUAT's reverse loop hits specific rules first. |
| **B1.3 Existing `PriconneRe-TL` `r:`/`sr:` collisions** | **147 / 871** `skill_action` templates, **2,535 / 2,747** `story_detail.title` (`Story/Story.txt`), **58 / 58** `dear_story_detail.title` (`Event/Event.txt`), **1,247 / 1,395** `item_data.item_name` (`Item/Memory Shard.txt`), **841 / 1,485** `equipment_data.equipment_name`, and **1,082 / 1,082** `quest_data.quest_name` (`World names.txt`) already match existing unmanaged regexes. Also, `archiver.py` currently skips `parsed.kind == "regex"` completely! | Add a **Regex Overlap & Collision Analyzer** to `indexer.py`, `auditor.py`, and `exporter.py`. Never emit an identical `regex.Original` that is already registered in a `Z`-side unmanaged file unless archiving it; detect and report overlap with existing `sr:`/`r:` rules; optionally support archiving exact-duplicate unmanaged regexes. |
| **B1.4 Multi-action skill descriptions vs single-action regexes** | `Character/Kyouka.txt:201,219` contains hand-crafted multi-action concatenated `r:` regexes (for UI panels joining multiple actions). Mimi's per-action `r:` rules match single-action displays (`skill_action.description` / `level_up_disp`) and `PriconneSkillTLFixup.dll`. | Keep Mimi's `skill_action` regexes anchored (`^...$`) to single-action strings so they never interfere with multi-action regexes in unmanaged `Character/*.txt`. |

---

### 2. Ownership, Single-Unit Consolidation & Global Non-JP Key Hazards

| Concrete Blocker | Empirical Impact | Mitigation |
|---|---|---|
| **B2.1 Row-level `SINGLE_UNIT` != Key-level Single-Unit** | **731 literal keys** appear across `>= 2` `SINGLE_UNIT` rows (e.g., `バトル開始時に自分の物理攻撃力を中アップする。` × 168 units; `ヒューマン` × 133; `美食殿` × 26; 89 `catch_copy`, 89 `favorite`, 89 `voice`, 77 `bg_name`, 59 `skill_data.description`). **882 literal keys** appear in BOTH `SINGLE_UNIT` and `GLOBAL`/`SHARED`. **413 keys** cross categories. For `skill_action` regexes (871 unique templates): **301** are true unit-only, **57** are 1 unit + unowned/enemy, **210** are multi-unit, **303** are unowned. | Replace row-level routing with **corpus-wide key-level ownership**: a literal 4-form key or `skill_action` template routes to `Name_ID.txt` **iff** 100% of its active DB occurrences belong to the exact same single `unit_id` (and 0 unowned/non-unit occurrences). Everything shared across `>= 2` units, mixed unit+non-unit, or unowned hoists to `1_Shared.txt`. |
| **B2.2 Pure ASCII/Numeric/Hex keys corrupt global XUAT dictionary** | Under `EnableTranslationScoping=False`, current `extraction_schema.json` extracts pure ASCII numbers/codes: `unit_profile.age` (358 ASCII rows like `'17'`), `birth_month` (358: `'1'`..`'12'`), `birth_day` (358: `'1'`..`'31'`), `height` (362: `'156'`), `weight` (355: `'46'`), `blood_type` (357: `'O'`,`'A'`,`'B'`,`'AB'`), `ex_equipment_category.category_base` (`red`/`yellow`/`blue`), `ex_equipment_category.outline` (`#D23232` — **starts with `#`!**), `skill_data.description` (`sample` × 34), `unit_profile.self_text` (`test` × 9). Exporting `'11'=November` or `'A'=A` would corrupt every `"11"`/`"A"` in the game UI! | Drop UI-metadata columns (`ex_equipment_category.category_base`, `ex_equipment_category.outline`) and pure-numeric columns (`unit_profile.birth_month`, `birth_day`, `height`). Add a deterministic **non-translatable filter** in `extractor.py`: skip entries with no Japanese characters unless explicitly whitelisted (retaining the 8 real JP values in `age`/`weight`/`blood_type` such as `享年17`, `中等部`, `全重量252`, `青`), and skip dummy strings (`sample`, `test`, `ohoho`). |
| **B2.3 Unresolved `room_unit_comments` (1,041 rows) & `unique_equipment_data` (372 rows)** | `relations.py:50` only resolves unit suffixes `(31, 32, 61)`, leaving **47 `unit_id`s (1,041 rows)** in `room_unit_comments` stuck as `SHARED` — **44 of 47** are suffix `02` (e.g., `100102` → `100101` Hiyori)! Meanwhile `unique_equipment_data` has **372 / 372 (100%)** deterministic match via `((equipment_id - 130000)//10 + 1000)*100 + 1`. | Extend `resolve_unit_id` suffix handling to include `02` (verified against `unit_data`). Optionally wire `unique_equipment_data` to unit ownership (see Open Question 1). |
| **B2.4 Filename `#` removal & 58 unresolved variant names** | `b60dceb` introduced `#` (`Kyouka_#103601.txt`). Additionally, **31 distinct `variant_jp`** values (58 units: `怪盗`, `リベレイター`, `フォールン`, `ウォーロック`, `リトルリリカル`, `ハツネ&シオリ`, `アキノ＆サレン`, `アン＆グレア`, `シズル&リノ`, `アストライア`, `アルファ`, `バニー`, `パイロット`, `シスター`, `ゴシック`, `コラボ`, `エアリアル`, etc.) are missing from `config/glossary_overrides.json`, and 2 playable units (`129001 エリス`, `135001 エリス（サマー）`) lack a base character mapping (`Unit_129001`). | Remove `#` everywhere (`Name_ID`, `Name(Variant)_ID`, `Unit_ID`). Populate all 31 missing `variants` + `エリス -> Eris` in `config/glossary_overrides.json`. Add an extraction warning whenever any playable `10xxxx–18xxxx` unit resolves to `Unit_ID` or drops a variant. |

---

### 3. `skill_action` Regex Bugs & Structured Pattern Recognition False Positives

| Concrete Blocker | Empirical Impact | Mitigation |
|---|---|---|
| **B3.1 Multiline `\n` breaks `_build_skill_action_regex` (8 real DB templates)** | `exporter.py:105` calls `re.escape(part)` on strings containing `\n`, emitting `\\\n` (a real line break!) that splits `r:"^...$"` across 2 physical lines and breaks XUAT parsing. | Escape literal chunks safely while encoding `\n` as `\n` (two chars: backslash + `n`), keeping every `r:` line strictly single-line. |
| **B3.2 Duplicate `{0}` placeholder overwrite (`action_id=316209102`)** | `'敵全体のＨＰが{0}％未満：[{1}]\n敵全体のＨＰが{0}％以上：[{2}]（飛行効果無視）'` uses `{0}` twice; `idx_to_group[part] = group_num` overwrites group 1 with group 3. | Map each `{N}` occurrence to its positional capture group list (or backreference `\1` for repeated `{0}` in pattern and `$1` in replacement), and round-trip verify with a synthetic sample string before emitting. |
| **B3.3 Narrow number pattern in `_build_skill_action_regex`** | `r"(\d+(?:\.\d+)?)"` fails on comma-grouped (`1,234`), signed (`-50`), or full-width (`１００`) numbers. | Use `r"([+-]?[0-9０-９,]+(?:\.[0-9０-９]+)?)"`. |
| **B3.4 `r:` vs `sr:` & global false-positive hazard in structured patterns** | Using `r:` on `^(.+)のエピソード第(\d+)話$` outputs half-JP `"ヒヨリ's Episode 2"`. Using unvalidated `sr:"^(.+)..."` globally (`EnableTranslationScoping=False`) risks hijacking dialogue/UI text and slows every lookup (`CacheRegexLookups=False`). Full-width digits (`第１話`) captured verbatim leak `Episode １`. | Use a **curated declarative `config/pattern_rules.json`** (never blind auto-generated wildcards) separating `r:` (numeric-only captures, e.g., `^第(\d+)話$`, `^ルナの塔 第(\d+)章 第(\d+)話$`) from `sr:` (proper-noun captures where `$1` is dictionary-verified). Add a **read-only `mimi analyze-patterns` suggester** for discovering new families and a **False-Positive Preflight Harness** testing every rule against all 220,272 `PriconneRe-TL` keys + 44,305 DB keys before export. Handle full-width digits explicitly or via literal fallback. |

---

### 4. Partial-Export Overwrite, Stale Files, Manual-Edit Sync & Undo Fidelity

| Concrete Blocker | Empirical Impact | Mitigation |
|---|---|---|
| **B4.1 Partial `--category` / `--unit` export clobbers consolidated files** | Under single-unit consolidation, `Kyouka_103601.txt` combines Character + HomeScreen + GuildHouse + Skills. Running `mimi export --category Skills --apply` currently filters SQL to `Skills` only and **overwrites `Kyouka_103601.txt` and `1_Shared.txt`**, silently wiping all other categories! It also breaks key-level sharing detection if filtered before grouping. | **Always resolve key-level ownership over the FULL active `mimi.db`**. Compile outputs at **complete target-file granularity**: filtering by `--unit` compiles every eligible category for those units; filtering by `--category` compiles complete target files for every affected unit/catalog + full `1_Shared.txt` (never a partial slice of a multi-category file!). |
| **B4.2 Orphaned `Text/MasterDB/` files left on disk after renames/hoisting** | If a unit's stem changes (e.g., variant added) or all keys hoist to `1_Shared.txt`, old managed files stay in `Text/MasterDB/`, causing stale duplicates. | On full export, diff `managed_files` against planned `Text/MasterDB/` paths; back up orphaned managed files to `data/archive/<run_id>/removed_managed/`, record them in `manifest.json` (reversible by `mimi undo`), and remove them. |
| **B4.3 `sync_manual_edits` silently drops manual regex edits & deletions** | `indexer.py:347` skips `parsed.kind == "regex"` and ignores deleted lines, then updates `file_sha256` — so the next `export --apply` silently destroys manual `skill_action` regex edits! | Teach `sync_manual_edits` to parse & reverse-map `r:` lines back to `skill_action` entries (via canonical pattern/template hash stored during export) and warn on unmanaged/unmapped regex edits or deleted lines instead of silently updating `file_sha256`. |
| **B4.4 Multi-run undo & post-edit append fidelity** | `undo --run-id <older>` can clobber newer runs; post-modified file fallback in `archiver.py:409-416` drops UTF-8 BOM, lacks duplicate-line idempotency, and doesn't guard against `#set` scope blocks. Dropping `*_legacy` also removes `archive_renames` complexity. | Enforce LIFO undo ordering by default (require `--force` for non-latest); preserve BOM and check idempotency on fallback append; track `removed_managed_files` in `manifest.json`; assert at runtime that `archive_dir` is strictly outside `priconne_tl_root / "src"`. |

---

### 5. Non-Unit Catalog Pairing & Strictly $0-Budget Workflow

| Concrete Blocker | Empirical Impact | Mitigation |
|---|---|---|
| **B5.1 Sibling fields split across files and AI batches** | `extraction_schema.json` splits `equipment_data` into `Equipment` + `EquipmentDescriptions`, `StoryTitles` into 6 files, `Quests` into 2, `Events` into 2, `Enemies` into 2, `ExEquipment` into 2, `Caravan` into 2. Worse, `ORDER BY source_table, field_path, entry_id` separates `item_name` from `description` by 1,817 lines and splits them into different AI workpacks! | Consolidate to **1 file per non-unit category** under `Text/MasterDB/`. Add `record_group_key` (supporting cross-table pairing like `room_item.id` ↔ `room_item_detail.room_item_id`) and `field_order`. Sort exports by `(table_order, numeric_record_group_key, field_order)`. In `splitter.py`, chunk by **atomic sibling record bundles** (never splitting one record across two workpacks) and inject already-translated sibling `en_text` into `context`! |
| **B5.2 Paid/token API execution embedded in core pipeline** | `OpenAICompatBackend`, `--backend api`, `MIMI_API_KEY`/`API_BASE`/`MODEL`, `mimi.bat` Option 1, and `README.md` still target paid APIs. | Delete `OpenAICompatBackend` and all paid API config/env/CLI/menu hooks. Keep `prepare` (Parallel Web AI) and `agent-cli` (Local Agent, hardened for Windows paths with spaces). Add a clean loopback-only `LocalSugoiAdapter` interface seam (`origin="sugoi_local"`, forced `DRAFT` status, full 7-gate validation) without bundling external dependencies. |
| **B5.3 Stale workpacks across game updates & glossary false positive** | `split_workpacks` leaves old completed `.prompt.md`/`.workpack.json` files inside `workspace/workpacks/` across updates. Also `validator.py` & `auditor.py` fire false-positive `GLOSSARY_VIOLATION` on `クリア` → `Clear` (quest clear vs character `Quria`). | Auto-prune/archive stale workpack files when regenerating `MANIFEST.json` (`split --clean`, default on for `run`). Add context-aware exclusions in `glossary_overrides.json` (e.g., `クリア` only checked as character name when not preceded/followed by quest-clear verbs like `クリアしよう`/`クリアで`/`をクリア`). |

---

## User Review Required

> [!IMPORTANT]
> **Breaking Layout & Ownership Changes**
> - All Mimi-managed output moves exclusively to `src/BepInEx/Translation/en/Text/MasterDB/`. Existing `*_legacy` folder/file renaming is removed entirely.
> - Because `Text/MasterDB/` (`M`) loads **before** `Character/`, `GuildHouse/`, `Home Screen/`, `Item/`, `Event/`, `Enemy/`, `Caravan/`, `Ex Equip/` (`A–L`) in XUAT's `Z → A` load order, **archiving duplicate lines from unmanaged `Text/` files is required for `MasterDB/` translations to take effect in-game**. Archives remain strictly outside `PriconneRe-TL/src/` (`D:\Leave-it-to-Mimi\data\archive\<run_id>\`) and fully reversible via `mimi undo`.

> [!WARNING]
> **Paid API Removal**
> - `OpenAICompatBackend`, `--backend api`, `MIMI_API_KEY`, `MIMI_API_BASE`, `MIMI_MODEL`, and `mimi.bat` Option 1 will be permanently removed to enforce a strictly $0-budget workflow.

> [!CAUTION]
> **Schema & Non-JP Filtering Reset**
> - Removing pure-ASCII/numeric/CSS fields (`unit_profile.birth_month/birth_day/height`, `ex_equipment_category.category_base/outline`, pure-ASCII `age`/`weight`/`blood_type`) and re-resolving `room_unit_comments` suffix `02` will re-classify ~1,900 junk rows as `REMOVED` and ~1,041 `room_unit_comments` rows as `SINGLE_UNIT` on the next `mimi extract`. Since 0 managed files have been applied yet, this transition is completely clean.

---

## Open Questions

> [!IMPORTANT]
> Please confirm your preference on these 4 design choices before execution:

1. **Single-Unit Consolidation Boundary (`Name_ID.txt`)**:
   - Core unit tables (`unit_data`, `unit_profile`, `unit_background`, `unit_comments`, `room_unit_comments`, unit-only `skill_data`, true unit-only `skill_action` literal + regex) will definitely live in `Name_ID.txt`.
   - For the 3 borderline table groups, what is your preference?
     - **`unique_equipment_data`** (372/372 map 100% deterministically to `unit_id`): **(Recommended)** Consolidate into `Name_ID.txt`, *or* keep as `Text/MasterDB/UniqueEquipment.txt`?
     - **`chara_story_status` + unit-owned `story_detail`** (bond story titles/subtitles): **(Recommended)** Consolidate unit-owned subtitles into `Name_ID.txt` (with repetitive `第N話` titles handled by regex in `1_Shared.txt`), *or* keep all story titles in `Text/MasterDB/StoryTitles.txt`?
     - **`event_navi_comment` / `caravan_navi_comment` / `seven_navi_comment`**: **(Recommended)** Keep grouped in `Text/MasterDB/Events.txt` and `Text/MasterDB/Caravan.txt` (feature-grouped rather than scattered across unit files), *or* fold single-unit rows into `Name_ID.txt`?

2. **Directory Structure Inside `Text/MasterDB/`**:
   - **(Recommended)** `Text/MasterDB/1_Shared.txt` + `Text/MasterDB/<Category>.txt` (~10–12 non-unit catalogs) + `Text/MasterDB/Units/Name_ID.txt` (~400 unit files in a `Units/` subfolder so `MasterDB/` root stays browsable), *or* completely flat directly under `Text/MasterDB/Name_ID.txt`?

3. **Existing `PriconneRe-TL` Regex Overlap Policy**:
   - **(Recommended)** Phase 1–4 treats existing unmanaged `PriconneRe-TL` `r:`/`sr:` rules (`Story/Story.txt`, `Status.txt`, `World names.txt`, `Item/Memory Shard.txt`) as read-only: Mimi detects overlaps, avoids emitting conflicting/shadowed duplicates, and emits only net-new curated rules (e.g., `chara_story_status`, true unit-only & shared `skill_action` regexes). Optionally add an explicit opt-in `--archive-duplicate-regexes` flag later?

4. **Non-Playable `unit_data` IDs (`19xxxx` NPCs/dummies, `40xxxx` summons, `9xxxxx` astral duplicates)**:
   - **(Recommended)** Route non-playable `unit_data` rows (outside playable `10xxxx–18xxxx`, or lacking `unit_profile` + skills) to `1_Shared.txt` rather than spawning `Unit_193001.txt` (`宝箱`) / `Unit_407701.txt` (`ぷちゴーレム`), *or* emit per-ID files for all 465 `unit_data` rows?

---

## Proposed Changes

The rollout is structured into **6 incremental, independently testable phases** ordered by dependency so `mimi.db`, extraction, and tests stay green after every phase.

```mermaid
flowchart TD
    P1["Phase 1: Schema, Filtering & Relation Hygiene\n(No #, 31 variants, suffix 02, non-JP filter, record_group_key)"]
    P2["Phase 2: Global Key-Level Ownership & Curated Pattern Engine\n(1_Shared.txt hoisting, skill_action regex fixes, pattern_rules.json + FP harness)"]
    P3["Phase 3: Text/MasterDB Exporter, Pairing & Archive/Undo Hardening\n(Drop *_legacy, full-file export, orphan pruning, LIFO undo)"]
    P4["Phase 4: Paired Workpacks, Manual-Edit Regex Sync & Auditor Upgrades\n(Atomic sibling chunks, regex sync-edits, A-L shadow check)"]
    P5["Phase 5: Strictly $0-Budget Workflow & Local Sugoi Seam\n(Remove paid API, harden agent-cli, add LocalSugoiAdapter contract)"]
    P6["Phase 6: Live Dry-Run Verification & Docs Cleanup\n(Full pytest + live DB/PriconneRe-TL dry-run + README/mimi.bat)"]
    P1 --> P2 --> P3 --> P4 --> P5 --> P6
```

---

### Phase 1: Schema, Non-JP Filtering & Relation/Naming Hygiene

Clean the foundation in `mimi.db` extraction, glossary naming, and relational ownership before changing export routing.

#### [MODIFY] [glossary_overrides.json](file:///D:/Leave-it-to-Mimi/config/glossary_overrides.json)
- Add `characters` override: `"エリス": "Eris"`.
- Add all 31 verified missing `variants` mappings (e.g., `"怪盗": "Phantom Thief"`, `"リベレイター": "Liberator"`, `"フォールン": "Fallen"`, `"ウォーロック": "Warlock"`, `"リトルリリカル": "Little Lyrical"`, `"ハツネ&シオリ": "Hatsune&Shiori"`, `"アキノ＆サレン": "Akino&Saren"`, `"アン＆グレア": "Anne&Grea"`, `"シズル&リノ": "Shizuru&Rino"`, `"アストライア": "Astraea"`, `"アルファ": "Alpha"`, `"バニー": "Bunny"`, `"パイロット": "Pilot"`, `"シスター": "Sister"`, `"ゴシック": "Gothic"`, `"コラボ": "Collab"`, `"エアリアル": "Aerial"`, `"サラサリア": "Sarasaria"`, `"ジオ・ゲヘナ": "Geo Gehenna"`, `"ドリームパーク": "Dream Park"`, `"サブマリン": "Submarine"`, `"パルフェクト": "Parfect"`, `"ヴァルキュリア": "Valkyria"`, `"ガンナー": "Gunner"`, `"イサナミ": "Izanami"`, `"ヴァルムドラッヘ": "Wurmdrache"`, `"ヴァードラッヘ": "Vardrache"`, `"ガルパン": "GuP"`, `"嚮導幼君": "Guiding Sovereign"`, `"覇瞳天星": "Kaiser"`, `"鬼面仏心": "Onimen"` — exact fan-TL variant spellings to be double-checked against `PriconneRe-TL` `Character/` filenames during execution).
- Add optional `glossary_exclusions` section (e.g., `クリア` excluded from `Quria` check when adjacent to quest-clear phrasing `クリアしよう|クリアで|をクリア|Round Clear`).

#### [MODIFY] [glossary_sync.py](file:///D:/Leave-it-to-Mimi/src/mimi/extract/glossary_sync.py)
- Update `GlossaryBundle.resolve_unit_name`: remove `#` from all returned `file_stem` values:
  - Base unit: `f"{base_en}_{unit_id}"` (e.g., `Kyouka_103601`)
  - Variant unit: `f"{base_en}({var_en})_{unit_id}"` (e.g., `Kyouka(Halloween)_110701`)
  - Unknown unit: `f"Unit_{unit_id}"`
  - Strip whitespace before `(` and avoid duplicate `_ID` suffixes.

#### [MODIFY] [relations.py](file:///D:/Leave-it-to-Mimi/src/mimi/extract/relations.py)
- Update `resolve_unit_id`: add suffix `2` (`suffix in (2, 31, 32, 61)`) to resolve the 44/47 `room_unit_comments` IDs (`100102` → `100101`).
- Add `unique_equipment_data` unit resolver (`((equipment_id - 130000) // 10 + 1000) * 100 + 1` validated against `self.units`) if approved in Open Question 1.
- Respect Open Question 1 & 4 boundaries (keep `event_navi_comment`, `caravan_navi_comment`, `seven_navi_comment` catalog-scoped if approved; distinguish playable vs non-playable `unit_data` IDs).
- Update fallback stem from `f"Unit_#{uid}"` to `f"Unit_{uid}"`.

#### [MODIFY] [extraction_schema.json](file:///D:/Leave-it-to-Mimi/config/extraction_schema.json)
- Remove non-translatable UI/metadata columns: `ex_equipment_category.category_base`, `ex_equipment_category.outline`, `unit_profile.birth_month`, `unit_profile.birth_day`, `unit_profile.height`.
- Add `"require_japanese": true` (default `true` for all fields, opt-out only where needed) so pure-ASCII numbers (`17`, `46`, `O`, `AB`, `0`, `1`) and dummy strings (`sample`, `test`, `ohoho`) are excluded before entering `mimi.db`.
- Unify `file_stem` so every non-unit category maps to **exactly 1 catalog file**:
  - `Equipment`: `equipment_data` (`equipment_name`, `description`) → `Equipment`
  - `ExEquipment`: `ex_equipment_category` (`category_name`) + `ex_equipment_data` (`name`, `description`) → `ExEquipment`
  - `Enemies`: `unit_enemy_data` (`unit_name`, `comment`) + `enemy_comment_override` (`comment`) → `Enemies`
  - `Items`: `item_data` (`item_name`, `description`) → `Items`
  - `Caravan`: `caravan_dish` + `caravan_navi_comment` → `Caravan`
  - `Events`: `event_navi_comment` + `seven_navi_comment` → `Events`
  - `GuildHouse` (non-unit furniture): `room_item` + `room_item_detail` → `Furniture`
  - `Quests`: `quest_area_data` + `quest_data` → `Quests`
  - `StoryTitles`: `story_detail`, `event_story_detail`, `dear_story_detail`, `tower_story_detail`, `seven_story_data`, `chara_story_status` → `StoryTitles` (for non-unit rows)
  - `Emblems` → `Emblems`, `Missions` → `Missions`, `Tips` → `Tips`, `UniqueEquipment` → `UniqueEquipment` (or consolidated per Open Question 1).
- Add explicit `record_group_column` (e.g., `room_item_detail` uses `room_item_id` to pair with `room_item.id`) and `field_order` integers for deterministic sibling pairing.

#### [MODIFY] [schema.sql](file:///D:/Leave-it-to-Mimi/src/mimi/db/schema.sql) & [store.py](file:///D:/Leave-it-to-Mimi/src/mimi/db/store.py) & [extractor.py](file:///D:/Leave-it-to-Mimi/src/mimi/extract/extractor.py)
- Add lightweight idempotent schema migration (`SCHEMA_VERSION = "2"`):
  - Add columns to `entries` (`record_group_key TEXT NOT NULL DEFAULT ''`, `field_order INTEGER NOT NULL DEFAULT 0`, `key_collapsed_sha TEXT NOT NULL DEFAULT ''`, `pattern_rule_id TEXT NOT NULL DEFAULT ''`).
  - Add `managed_regex_map` table (`rel_path`, `pattern`, `template_jp`, `entry_ids_json`) so `sync_manual_edits` can reverse-map edited `r:` rules back to DB entries!
- Apply non-JP / dummy-string filter in `extractor.py` and populate `record_group_key`, `field_order`, and `key_collapsed_sha`.

---

### Phase 2: Global Key-Level Ownership & Curated Structured Pattern Engine

#### [NEW] [pattern_rules.json](file:///D:/Leave-it-to-Mimi/config/pattern_rules.json)
- Curated, versioned registry of safe structured patterns, e.g.:
  - `chara_story_episode`: `sr:"^(.+)のエピソード第(\d+)話$"="$1's Episode $2"` (covers 1,629 `chara_story_status` rows, 0 existing coverage in `PriconneRe-TL`!).
  - `bare_episode_halfwidth`: `r:"^第(\d+)話$"="Episode $1"` (overlap-checked against `Story/Story.txt:89`).
  - `tower_chapter_ep`: `r:"^ルナの塔 第(\d+)章 第(\d+)話$"="Tower of Luna Ch. $1 Ep. $2"` (149 rows).
  - `tower_chapter_op`: `r:"^ルナの塔 第(\d+)章 オープニング$"="Tower of Luna Ch. $1 Opening"` (30 rows).
  - `main_chapter_ep`: `r:"^第(\d+)章 第(\d+)話$"="Chapter $1 Episode $2"` (145 rows).
  - Each rule declares `rule_id`, `kind` (`r` | `sr`), `pattern`, `replacement`, `target_tables`, `requires_group1_translation` (bool), and `enabled` (bool).

#### [NEW] [patterns.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/patterns.py)
- **Rule loader & matcher**: Evaluates curated `pattern_rules.json` against active DB entries.
- **False-Positive Preflight Harness**: Tests every enabled rule against ALL `tl_corpus_entries` + ALL `entries` outside `target_tables`. Any unintended match blocks emission with a diagnostic warning (zero blind wildcards!).
- **Overlap Checker**: Checks whether an identical `regex.Original` already exists in a `Z`-side unmanaged `PriconneRe-TL` file (which would shadow `MasterDB/`) or whether existing `sr:` rules (`Story/Story.txt`, `Item/Memory Shard.txt`, `World names.txt`) already translate the entry.
- **Read-only Pattern Suggester** (`analyze_repetitive_patterns`): Scans untranslated DB tables for high-frequency anchored structural templates (`>= 10` instances) and emits a review report for the maintainer (never auto-activating unreviewed regexes).
- **Fixed `build_skill_action_regex(jp, en)`**:
  - Escapes static segments without breaking `\n` across physical lines (emits `\n` inside the quoted regex pattern).
  - Supports duplicate placeholders (`{0}` appearing twice in `action_id=316209102`) using per-placeholder capture index lists / backreferences.
  - Matches comma-formatted, signed, and full-width numbers: `([+-]?[0-9０-９,]+(?:\.[0-9０-９]+)?)`.
  - Round-trip validates generated `r:"..."="..."` with `parse_xuat_line` + synthetic `re.fullmatch` test before returning.

#### [NEW] [ownership.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/ownership.py)
- Computes **global key-level routing** across the entire `ACTIVE` set in `mimi.db`:
  - Groups literal entries by `trimmed_collapsed_sha` and `skill_action` regex entries by exact normalized `decoded_jp` template.
  - Classifies each unique key/template:
    - **Pattern-covered** (matched by an active verified `pattern_rules.json` rule): routed to `1_Shared.txt` as a single regex rule (not N literals).
    - **True Single-Unit** (100% of occurrences belong to 1 playable `unit_id` from unit-consolidated tables, 0 non-unit/unowned occurrences): routed to `MasterDB/Units/<stem>.txt` (or `MasterDB/<stem>.txt` per Open Question 2).
    - **Shared / Cross-Unit / Unowned** (`>= 2` units, mixed unit + non-unit, or unowned unit/skill entries): hoisted to `MasterDB/1_Shared.txt`.
    - **Pure Non-Unit Catalog** (all occurrences belong to a single non-unit catalog category, 0 unit occurrences): routed to `MasterDB/<Category>.txt`.
    - **Cross-Category Non-Unit** (key appears in `>= 2` non-unit catalogs): hoisted to `MasterDB/1_Shared.txt`.
  - Guarantees **100% key disjointness** across all generated `Text/MasterDB/` files!

---

### Phase 3: `Text/MasterDB/` Exporter, Sibling Pairing & Archive/Undo Hardening

#### [MODIFY] [exporter.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/exporter.py)
- **Root under `Text/MasterDB/`**: Prefix all managed `rel_path`s with `MasterDB/` (`MasterDB/1_Shared.txt`, `MasterDB/Units/<stem>.txt`, `MasterDB/<Category>.txt`).
- **Drop all `*_legacy` renaming**: Delete `_choose_legacy_name`, `_is_dir_mimi_managed`, `renames_planned`, and `archive_renames` execution. `export_translations` never renames any unmanaged directory or file.
- **Global ownership + complete target-file compilation**:
  - Call `ownership.py` over the FULL active DB first.
  - When `--unit` or `--category` is specified, determine the affected complete target files and compile **all eligible entries belonging to those files** (never partial slices!).
- **Strict comment & format hygiene**:
  - Emit only `//` comments (header line 1 `// [mimi:managed] ...`, section headers `// --- ... ---`); zero `#` lines anywhere.
  - Pair sibling record fields adjacently in non-unit catalog files using `(table_order, numeric_record_group_key, field_order)` with a blank line between multi-field records.
  - Within every file containing regexes, emit literal `Key=Value` lines first, then regex rules sorted **general → specific (top → bottom)** so XUAT's reverse scan matches specific rules first.
  - Run the **Disjointness & Shadowing Preflight**: verify `1_Shared.txt` regexes do not shadow unit regexes, and warn on any `A–L` unmanaged literal/regex shadowing if archiving is disabled.
- **Orphaned managed file cleanup**: On full exports, back up and remove obsolete `MasterDB/` files no longer in the plan, logging them in `manifest.json["removed_managed_files"]`.
- **Save `managed_regex_map`** rows for every emitted `skill_action` regex so `sync-edits` can reverse-sync manual edits.

#### [MODIFY] [archiver.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/archiver.py)
- **Hard path boundary guard**: Assert `archive_root` is NOT inside `tl_root / "src"` (raise `ValueError` if misconfigured).
- **Drop `*_legacy` directory pruning** and legacy-rename undo steps (keep backward-compatible no-op handling if an old manifest has `"renames": []`).
- **Support `removed_managed_files` restoration** in `undo_run`.
- **Harden `undo_run` fidelity**:
  - Enforce LIFO ordering when multiple `ACTIVE` runs exist (block non-latest undo unless `force=True`).
  - Preserve UTF-8 BOM and check line idempotency when appending to post-modified unmanaged files; warn if file ends inside an unclosed `#set` block.
  - Restore full `managed_files` row metadata (`file_sha256`, `entry_count`, `category`, `unit_id`).
- **Optional exact-duplicate regex archival** (behind opt-in flag per Open Question 3) so `Z`-side duplicate regexes can be cleanly superseded when desired.

---

### Phase 4: Paired Workpacks, Manual-Edit Sync & Auditor Upgrades

#### [MODIFY] [splitter.py](file:///D:/Leave-it-to-Mimi/src/mimi/workpack/splitter.py)
- **Exclude pattern-covered entries**: Skip active entries already covered by an active verified `pattern_rules.json` rule so Web AI / Agents never waste effort translating 1,629 `...のエピソード第N話` strings.
- **Remove `#` from `workpack_id`** (matching `Name_ID` / `Name(Variant)_ID`).
- **Atomic sibling-field batching**:
  - Group non-unit catalog entries by `(category, source_table_or_pair_group, record_group_key)` and order fields by `field_order`.
  - Chunk by **whole record bundle** (never splitting `equipment_name` and `description` or `title` and `sub_title` across two workpacks!).
  - Inject already-translated sibling fields into `context["sibling_en"]` so partial updates keep terminology 100% consistent.
  - For single-unit consolidation, optionally allow `--unit` workpacks to group a unit's untranslated entries coherently with its voice profile.
- **Stale workpack hygiene**: Add `clean_stale: bool = True` to prune obsolete `.workpack.json`/`.prompt.md` files from `workspace/workpacks/` before writing a new `MANIFEST.json`, keeping repeated game-update cycles clutter-free.

#### [MODIFY] [indexer.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/indexer.py) & [seeder.py](file:///D:/Leave-it-to-Mimi/src/mimi/xuat/seeder.py)
- Simplify corpus ownership from 3-state (`MANAGED`, `LEGACY_RENAMED`, `UNMANAGED`) to clean 2-state (`MANAGED` under `MasterDB/` or `[mimi:managed]` header, `UNMANAGED` everywhere else; retain `LEGACY_RENAMED` in SQL CHECK constraint only for backward DB compatibility).
- **Upgrade `sync_manual_edits`**:
  - Handle BOTH `entry` lines and `regex` lines (using `managed_regex_map` to map edited `r:` replacements back to `{0}`/`{1}` `en_text` on linked `skill_action` entries!).
  - Detect deleted lines or unrecognized manual regex edits and report them clearly instead of silently advancing `file_sha256`.
  - Keep `seeder.py` conservative and scoped to `UNMANAGED` files.

#### [MODIFY] [validator.py](file:///D:/Leave-it-to-Mimi/src/mimi/workpack/validator.py) & [auditor.py](file:///D:/Leave-it-to-Mimi/src/mimi/audit/auditor.py)
- Apply `glossary_exclusions` to eliminate false-positive `クリア` → `Quria` flags on quest-clear strings.
- Add **XUAT Precedence & Shadowing Audit Checks** in `auditor.py`:
  - `MASTERDB_SHADOWED_BY_UNMANAGED`: unmanaged `A–L` literal key overriding a `MasterDB/` key.
  - `REGEX_EXACT_DUPLICATE_SHADOWED`: identical `regex.Original` in `Z`-side unmanaged file blocking a `MasterDB/` regex.
  - `REGEX_CROSS_FILE_OVERLAP`: `1_Shared.txt` regex matching unit-only regex inputs.

---

### Phase 5: Strictly $0-Budget Workflow & Future Local Sugoi Translator Seam

#### [MODIFY] [backends.py](file:///D:/Leave-it-to-Mimi/src/mimi/runner/backends.py)
- **Remove** `OpenAICompatBackend` and all `urllib` paid HTTP API logic completely.
- **Keep** `PrepareOnlyBackend` (`prepare`, default) for Parallel Web AI sessions.
- **Harden** `AgentCLIBackend` (`agent-cli`): fix Windows path quoting (strip outer quotes cleanly after `shlex.split` on Windows or build `argv` from template tokens without corrupting paths containing spaces like `C:\[Gacha]\...`), and support `--dry-run` command preview.
- **Add future Local Sugoi Translator seam (`LocalSugoiBackend` stub/contract)**:
  - Registered under backend name `sugoi-local` (disabled by default until user configures a local loopback endpoint on `127.0.0.1:<port>`).
  - Enforces **loopback-only** host validation (`127.0.0.1` / `localhost` / `::1`) so it can never call a remote paid API.
  - Strictly tags all outputs `origin="sugoi_local"` and forces `promote_clean=False` (always enters `mimi.db` as `DRAFT` for Web AI / Agent / human review before export).

#### [MODIFY] [config.py](file:///D:/Leave-it-to-Mimi/src/mimi/config.py) & [default_config.json](file:///D:/Leave-it-to-Mimi/config/default_config.json)
- Remove `api_base`, `model`, `api_key_env`, `concurrency`, `max_retries` from `RunnerConfig` and `default_config.json`; remove `MIMI_API_BASE` and `MIMI_MODEL` env mappings.
- Add `RunnerConfig.sugoi_url: str = "localhost:14366"` (loopback default `127.0.0.1` port `14366`, unused unless `--backend sugoi-local` is invoked) and `managed_subdir: str = "MasterDB"`.

#### [MODIFY] [pipeline.py](file:///D:/Leave-it-to-Mimi/src/mimi/runner/pipeline.py), [cli.py](file:///D:/Leave-it-to-Mimi/src/mimi/cli.py), [env_builder.py](file:///D:/Leave-it-to-Mimi/src/mimi/workpack/env_builder.py), [mimi.bat](file:///D:/Leave-it-to-Mimi/mimi.bat), [README.md](file:///D:/Leave-it-to-Mimi/README.md)
- Remove `--backend api` from `cli.py` and `pipeline.py`; choices become `["prepare", "agent-cli", "sugoi-local"]`.
- Add `mimi analyze-patterns` subcommand (read-only pattern discovery & false-positive check).
- Add pre-export `sync-edits` guidance in `run_finish_pipeline` and `env_builder.py` (`AGENTS.md` / `GEMINI.md` / `PARALLEL_WEB_AI_GUIDE.md` updated to describe paired sibling records, `Text/MasterDB/`, and repeatable update workflow).
- Replace `mimi.bat` Option 1 (`API backend`) with `1. Prepare Parallel Web AI Workspace (Update Delta)` and `2. Run Local Agent CLI Backend`, plus `Sync Manual Edits` option.

---

### Phase 6: Verification, Regression Suite & Live Dry-Run Validation

#### [MODIFY] Existing Tests & [NEW] Targeted Tests
- Update [test_extract_and_delta.py](file:///D:/Leave-it-to-Mimi/tests/test_extract_and_delta.py), [test_exporter_archive_and_undo.py](file:///D:/Leave-it-to-Mimi/tests/test_exporter_archive_and_undo.py), [test_workpack_split_import_validate.py](file:///D:/Leave-it-to-Mimi/tests/test_workpack_split_import_validate.py), [test_runner_pipeline.py](file:///D:/Leave-it-to-Mimi/tests/test_runner_pipeline.py), [test_indexer_and_seeder.py](file:///D:/Leave-it-to-Mimi/tests/test_indexer_and_seeder.py), [test_auditor.py](file:///D:/Leave-it-to-Mimi/tests/test_auditor.py).
- Add dedicated unit tests covering:
  - No `#` in filenames and zero `#` comment lines in exported files.
  - Global key-level hoisting to `1_Shared.txt` (including multi-unit literal keys, cross-category keys, and multi-unit vs true single-unit `skill_action` regexes).
  - Multiline & duplicate-placeholder `skill_action` regex round-tripping.
  - Structured pattern rules (`r:` vs `sr:`) + false-positive preflight rejection.
  - Partial `--category` / `--unit` export preserving all other categories in consolidated `Name_ID.txt` and `1_Shared.txt`.
  - Orphaned `MasterDB/` file cleanup + full `mimi undo` restoration (including LIFO guard & BOM preservation).
  - Atomic sibling-field pairing in both non-unit catalog exports and chunked AI workpacks.
  - `sync_manual_edits` round-trip for manually edited `r:` regexes.
  - Strict $0-budget checks (paid API symbols removed; `sugoi-local` rejects non-loopback URLs).

---

## Verification Plan

### Automated Tests
1. **Unit & Integration Test Suite**:
   ```powershell
   py -3.12 -m pytest -v
   py -3.12 -m ruff check src tests
   ```
2. **Real-Data Dry-Run Against Live `master_cdb_derived.db` & `PriconneRe-TL` (Zero Mutations to `PriconneRe-TL`)**:
   ```powershell
   # Using a temporary workspace DB so data/mimi.db and PriconneRe-TL stay untouched
   py -3.12 -m mimi --workspace-db data/mimi_verify.db extract
   py -3.12 -m mimi --workspace-db data/mimi_verify.db index-tl
   py -3.12 -m mimi --workspace-db data/mimi_verify.db seed
   py -3.12 -m mimi --workspace-db data/mimi_verify.db analyze-patterns
   py -3.12 -m mimi --workspace-db data/mimi_verify.db export --min-status SEEDED --dry-run --json
   py -3.12 -m mimi --workspace-db data/mimi_verify.db audit
   ```
   Verify from dry-run JSON/staging output (`out/xuat/MasterDB/`):
   - Zero `#` characters in any output filename under `out/xuat/MasterDB/`.
   - Zero `#` comment lines and zero multiline broken `r:` rules across all staged files.
   - Zero duplicate literal keys or duplicate `regex.Original` strings across all staged files (`1_Shared.txt`, unit files, non-unit catalogs).
   - Zero `folders_to_rename` (`*_legacy` completely gone).
   - Zero pure-ASCII/numeric/CSS junk keys exported.
   - Sibling fields paired adjacently in `Equipment.txt`, `Items.txt`, `Caravan.txt`, `Enemies.txt`, `ExEquipment.txt`, `Furniture.txt`.
   - `PriconneRe-TL` `git status` remains 100% clean after dry-run.

### Manual Verification
1. Inspect sample staged files in `out/xuat/MasterDB/`:
   - `out/xuat/MasterDB/1_Shared.txt` (verify shared keys, shared `skill_action` regexes, curated structured `r:`/`sr:` rules, no leading `_`).
   - One base unit & one variant unit (e.g., `Kyouka_103601.txt`, `Kyouka(Halloween)_110701.txt`) confirming single-unit consolidation + unit-only `skill_action` regexes.
   - One multi-field catalog (e.g., `Equipment.txt` or `Caravan.txt`) + one generated `.prompt.md` workpack confirming sibling pairing.
2. On first controlled `--apply` to a test branch/copy of `PriconneRe-TL`, verify `git status` shows new files strictly under `Text/MasterDB/`, archives strictly under `D:\Leave-it-to-Mimi\data\archive\`, `mimi undo --latest` restores `PriconneRe-TL` to byte-identical `git diff == 0`, and launch Priconne with `ALT+R` to verify XUAT loads `Text/MasterDB/` cleanly without console regex errors.
