# Data notes: what was found in the data and what was changed

This file records every hand decision and every rule added because of something
found in the data, from the audit of the old corpus to the corpus v1 build. Each
entry says what was found, an example, what changed, where the change is recorded,
and who decided it. Counts come from the files named; nothing here replaces them.

"Author" means the decision was made by the author. "During collection, pending
author review" means the change was made while building the corpus and is marked
in its file for the author to confirm or reverse.

Last updated: 23 November 2026.

## 1. Audit of the old corpus

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| The old live corpus had 303 documents, many not Indian | Euphrates (Turkey, Syria, Iraq) | Rebuilt from scratch; the old files stay in `legacy/` | `results/audit/cleaning_report_2026-11-18.md` | Author |
| 178 documents had a Wikidata country other than India | Colosseum, Versailles, Persepolis | Dropped | `results/audit/indian_check_2026-11-18.csv` | Rule, checked by author |
| 42 documents had no clear country on Wikidata, so no rule could decide | Julius Caesar and Ashoka both have no country | Each judged by hand: 27 dropped, 15 kept | same CSV, `author_checked = yes` | Author |
| A historical figure's tie to India runs through a historical polity, not a modern country | Tipu Sultan: Kingdom of Mysore; Ashoka: Maurya Empire | Kept, with the polity as the reason | same CSV, `note` column | Author |
| A source URL pointed to a disambiguation page | Palace of the Popes | Dropped | same CSV | Author |
| 7 Indian documents were duplicate copies of another document | Pattadakal, Brihadisvara Temple, Sanchi Stupa (twice), Golconda, Nalanda Mahavihara, Hampi | One copy kept per duplicate group | same CSV, `duplicate_group` | Rule |

## 2. Choosing the seed entities

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| The obvious dynasty rule ("type dynasty, country India") misses most major polities | Chola, Mughal, Gupta, Hoysala, Rashtrakuta, Vijayanagara are typed "historical country"; several have no country | Dynasties also taken through their capital (P36) in India | `docs/decisions/0002-seed-strata-and-sampling.md` | Author |
| Colonial administrative units came in as dynasties | British Raj, Company rule in India, Dominion of India, Ajmer-Merwara, Eastern States Union | 5 removed | `data/seeds/curated/dynasty_scan.csv` | Author |
| Wikidata covers culture thinly and inconsistently | Dance forms recorded as subclasses; intangible heritage lists mixed with Malaysian, Dutch and Iraqi lists; crafts with a geographical indication not recorded | Culture strata built from Wikipedia lists, every item checked on Wikidata | decision 0002 | Author |
| Culture candidates included parts and terms rather than forms | Alarippu (a piece within Bharatanatyam), Melattur style, Arohana and Janya raga (theory terms), Temple dance (a general concept), a person | 33 of 110 removed | `data/seeds/curated/culture_scan.csv` | Author |
| Legendary figures passed the people date rule | Janamejaya, Alli Raani | Removed | `data/seeds/curated/people_scan.csv` | Author |
| Six people dated 1850 or later are tied to seeded sites | Le Corbusier, George Wittet, Axel Haig, F. W. Stevens, Aga Khan III, Nripendra Narayan of Cooch Behar | Kept | same file | Author |
| Non-Indian people passed every automatic rule through one link to a seeded site | Johann Wolfgang von Goethe; Catherine of Valois (born 1401) | Removed | same file | During collection, pending author review |
| Global styles came in through real style statements on Indian buildings, but their articles are about other countries | Gothic, baroque, Victorian, brutalist, Manueline, Moroccan, Seljuk architecture | 15 removed as document seeds; they stay graph nodes | `data/seeds/curated/style_scan.csv` | During collection, pending author review |
| Some styles are global but centred on India | Buddhist architecture, Greco-Buddhist art, rock-cut architecture | Kept | same file | During collection, pending author review |
| One seed has no English label | `Q11934612` | Not changed yet; to trace | — | Open |
| Seed sampling depended on Python's set order, so the seed list changed between runs | — | Sampling made order-independent; the list is byte-identical across runs | `src/corpus/seeds.py`, `tests/test_seeds.py` | Fix |

After the people and style scans, the seeds went from 1,215 to 1,196.

## 3. Growing the entity lists

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| One link from the seeds reaches 4,329 entities, 2,000 in scope with an article, but in a sample of 50 only about 20 were heritage | Districts and cities through "located in"; modern musicians through "genre"; universities; a wildlife sanctuary; a book | Neighbours kept only under heritage classes, people by the date rule, institutions excluded; places stay graph nodes: 568 kept | decision 0015, `src/corpus/neighbour_select.py` | Author (rule), checked on samples |
| Heritage classes still let modern things through | Jaipur International Airport (a built structure), Jaipur International Film Festival (a festival) | Airports, film and literary festivals, films, list articles excluded | `src/corpus/neighbour_select.py` | During collection |
| Illuminated manuscripts were missed | Victoria and Albert Akbarnama | Manuscript, painting, sculpture and inscription classes added | same file | During collection |
| Some heritage works have no date on Wikidata | Tutinama, Tarikh-i Alfi | Left out by the "before 1900" rule for literary works | same file | Rule |
| A removed seed came back as a neighbour | Catherine of Valois | Seed hand-scan removals applied to all lists | same file | During collection |
| 109 neighbours were also ASI monuments | — | Kept once, in the ASI list | same file | During collection |
| The seed ASI sample (about 500) left out 469 ASI monuments with English articles | — | Added as their own list, so the seed sample and its random draws stay unchanged | `src/corpus/asi_remainder.py`, decision 0015 | During collection |
| Most Indian temples, forts, mosques and palaces with articles were in no list | 3,516 such entities (2,357 of the 4,569 with articles are Hindu temples) | Added as a class-based list | decision 0018, `src/corpus/class_list.py` | Author |

## 4. Wikipedia text

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Reference and link sections survive text extraction as headings with little text | "See also", "References", "External links" | Cut from the first such heading to the end | `src/corpus/wikipedia_collector.py` | Rule |
| The Hindi and Kannada versions of those headings vary a lot | ಇದನ್ನೂ ನೋಡಿ, ಸಹ ನೋಡಿ, ಬಾಹ್ಯ ಸಂಪರ್ಕಗಳು, ಮತ್ತಷ್ಟು ಓದುವಿಕೆ; यह सभी देखें, सन्दर्भ | Lists extended from the most common last headings in the collected articles, which every run reports | same file; `most_common_last_headings` in `results/collection/` | Rule |
| A few seeds lead to disambiguation, empty or missing pages, or two seeds to one page | 2 English disambiguation pages, 3 shared pages | Skipped and counted | `results/collection/wikipedia_seeds_v1.json` | Rule |
| Some articles are stubs | Records of 21 characters | Not changed yet; a minimum length belongs to the cleaning step | — | Open |

## 5. Museum and library records found by seed name

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Collection searches match the name anywhere | "Sun Temple" returns Baalbek and Rome; "Valley of Flowers National Park" returns Yosemite | Kept only when every word of the seed's name is in the record's identifying fields and the record's place names India | `src/corpus/matching.py` | Rule |
| Exact-phrase matching missed real objects | Chamba rumals catalogued as "Cover (Rumal)" with culture "India (Himachal Pradesh, Chamba)" | Words may appear in any order | same file | Rule |
| Long descriptions contain common words by chance | Cleveland: a Surya painting and a Navagraha frieze matched "Sun Temple" | Words must be in the short fields, or the exact name in the description | `src/corpus/cleveland_collector.py` | Rule |
| A dynasty's short name is often something else | "Nanda" matched paintings of Nanda, Krishna's foster-father; "Matsya" the fish avatar of Vishnu; Shunga-period railings for "Kadamba" and "Mitra" | A dynasty name must sit next to a polity word ("Nanda dynasty", "period of the Nandas", "Raja of Marwar", "Mughal India") | `src/corpus/matching.py` | Rule |
| A title directly before a name is usually a person | "Prince Sur Singh Rathor of Bikaner" matched the Sur Empire | Titles count only with "of" before the name | same file | Rule |
| Two dynasties share one name | Pala Empire (Bengal) and Pala dynasty (Kamarupa) | A name's bracketed qualifier must appear in the record | same file | Rule |
| The Met's search ignores its public-domain filter | 404 of about 1,000 objects looked at were not public domain | Each object's own flag is checked | `src/corpus/met_collector.py` | Rule |
| Wellcome's search without quotes matches any word | "Silk Road sites in India" returned a German medical book | Phrase search | `src/corpus/wellcome_collector.py` | Rule |
| Wellcome's Indian manuscripts are catalogued under Sanskrit titles, not seed names | A phrase search for "Mughal" returns one manuscript | Accepted: Wellcome gives pictures only (55) | `results/collection/wellcome_seeds_v1.json` | Accepted limit |
| Wellcome's digitised items often carry CC BY-NC | — | Only Wellcome's own catalogue text (CC0) is used, never the item | decision 0016 context, `src/corpus/wellcome_collector.py` | Rule |
| Short or common seed names match unrelated records | "Sua" matches Italian ("sua"); "Lotus Temple" (Delhi) matched the Golden Lotus tank in Madurai; "Khyal" a modern poem; "Gopala" an editor named Gopala Bhatta; "Francis Xavier" a nun named after him | Not fully fixable by rules; reported in the data card | `docs/data_card.md` | Accepted limit |

## 6. Internet Archive texts

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| No stated licence for uploader-written descriptions | — | The document is the public-domain OCR text, never the description | decision 0016 | During collection |
| Language metadata is often wrong | An English edition tagged Hindi; Urdu books tagged Hindi; parliament records tagged "English, Hindi" | The text's script decides the language; metadata only separates Hindi from other Devanagari languages | `src/corpus/internet_archive_collector.py` | Rule |
| Real Indian texts never mention "India" in their metadata | Matta Vilasa Prahasana (tagged Hindi), a Dictionary of Hindustani Classical Music (tagged Sanskrit) | An Indian-language tag also counts as pointing to India | same file | Rule |
| A surname matched a dynasty | Urdu books by an author named Varman for "Varman dynasty" | Dropped by the script rule (Arabic script); the dynasty rule applies too | same file | Rule |
| Modern government records are marked public domain by uploaders | Lok Sabha debates such as "Widening of Grand Trunk Road (2009)" | Items dated 1950 or later left out | same file | Rule |
| Many items have no date field; their titles often carry a modern year | "Rajput Painting by Basil Gray … 1948", "… Rowland 1953", "… Randhawa 1963" | The year is taken from the title when the date is missing; items with no year anywhere are left out (90), as their public-domain mark cannot be checked | same file | Rule |
| Sanskrit in Devanagari can be tagged Hindi | Yoga Vasishta (Sanskrit commentary) | Not fixable by script; reported | `docs/data_card.md` | Accepted limit |
| The Imperial Gazetteer of India was uploaded many times: 118 public-domain items are 52 distinct texts | Up to 5 scans of one volume (1885–1908 editions) | Repeat scans found by text overlap; the longest copy of each kept, 66 dropped | `src/corpus/ia_series_collector.py`, `repeat_scan_groups` in `results/collection/internet_archive_series_v1.json` | Rule |
| Each gazetteer volume is very long (median about 1.35 million characters) | — | Kept whole in the corpus; split into passages at indexing (decision 0016) | decision 0016 | Rule |

## 7. Museum objects collected by place, and their entity links

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Name searches found few objects (Met 42, Cleveland 124) | — | Objects collected by place (India), then linked to entities | decision 0017 | Author |
| The Met's search returns at most 500 IDs a page | 4,367 found, 100 returned by default | Paged with an offset | `src/corpus/met_place_collector.py` | Fix |
| The Art Institute of Chicago licenses its description field differently | Its API states description CC BY 4.0, all other fields CC0 | Records using a description carry CC BY 4.0 (28 of 347) | `src/corpus/chicago_collector.py` | Rule |
| Museum fields use short forms of names | "Mughal India", "Chola period", "Kotah" | Short forms derived from labels ("Mughal Empire" → "Mughal"); aliases used ("Mughal India" is an alias of Mughal Empire, "Banaras" of Varanasi) | `src/corpus/link_objects.py`, gazetteer | Rule |
| "Delhi Sultanate" shortened would become the city of Delhi | — | "Sultanate" is never removed | same file | Rule |
| Short forms of district names are ordinary words | "South district" → "South"; "Krishna district" turned the deity Krishna into a district; "Slave dynasty" → "slave" | Common-word short forms dropped; free text uses full names only | same file | Rule |
| A city and its district share a name | Lucknow and Lucknow district | A full name wins over a short form made from another entity's name | same file | Rule |
| Two different places share a name | Patan (two towns), Bijapur | Kept as candidates in the links file with confidence 1/n, not in the record's entity links | same file | Rule |
| A qualified entity also has unqualified aliases | Pala dynasty (Kamarupa) also has the alias "Pala dynasty" | The qualifier applies to all of an entity's names | same file | Rule |
| Most Chicago records give only "India" as their place | 238 of 347 linked to India only | Accepted; reported | `results/linking/object_links_v1.json` | Accepted limit |
| The Met's culture field names periods as well as places | "Indian, Mughal" on arms and armour | The Met culture field is also read as a period field, matched only against polities (period links 335 → 552) | `src/corpus/link_objects.py` | Rule |
| Many Met objects say only "Indian" or nothing finer | 839 of 2,881, mostly Islamic Art and Arms and Armor | Linked to India only and counted as unlinked; no detail is invented | `results/linking/object_links_v1.json`, `docs/data_card.md` | Accepted limit |
| A place name is also an ordinary word in an object's title | "Kangan" (a town) matched objects titled "Kangan (Bracelet)", *kangan* being a bangle | Left as a layer 3 mention (never a core link); measured by the link check | `data/corpus_v1/links_v1.jsonl.gz` | Accepted limit |

## 8. The snapshot

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| The same object or page was reached by more than one collector or list | Objects found by seed name and again by place; temples in the class list that are also another entity's article | Merged into one record with all entity links (176) | `data/corpus_v1/manifest.json` | Rule |
| The snapshot passed the 50 MB limit for git (52 MB) | — | Kept out of git; the manifest, a 103-record sample and the data card stay in git; the snapshot and raw responses go to Zenodo and Hugging Face at release | decision 0004, `.gitignore` | Author |

Link precision per layer is measured on the author's check of
`results/linking/link_check_sample_v1.csv` (200 links).

## 9. The core graph

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Museum objects' own Wikidata items say which museum holds them, so the holding museum became the top hub and linked objects by source | Cleveland Museum of Art, 2,797 "location" (P276) edges | Statement edges to the five source institutions (Cleveland, Met, Art Institute of Chicago, Wellcome Collection, Internet Archive) are skipped and counted (2,798) | `src/graph/core_graph.py`, `results/graph/core_v1.json` | Author (21 Nov 2026) |

## 10. Explorer data (interface)

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Some entities have more than one truthy coordinate (P625) | Rivers, regions, serial sites | The first truthy statement is the map point; the count is reported | `src/explorer/build.py`, `results/explorer/explorer_v1.json` (`several`) | Rule, during the build (22 Nov 2026), pending author review |
| One coordinate is on another globe | A value with globe Q405 (the Moon) | Not placed | same files (`not_earth`) | Rule, during the build, pending author review |
| Two corpus sites carry coordinates that look wrong on Wikidata | Kali Masjid (Q121843253) at longitude -77.5, likely a sign error; Jama Masjid, Kanchipuram (Q6127159) placed in Iran | Overridden locally, each value read from a saved source: Kali Masjid takes Wikidata's latitude with the English Wikipedia article's longitude (each source has one error; together they fall in Bidar, as Wikidata's description says); Jama Masjid takes the article's point. Wikidata is not edited during the study | `data/seeds/curated/entity_overrides_v1.csv`, `src/corpus/overrides.py`, `data/raw/overrides_v1/` | Author, 2 Dec 2026 |
| A corpus site is placed in Liverpool | Sri Muthumariyamman Temple (Q19605756) | Checked: it is the temple in Pudukkottai, Tamil Nadu (Tamil label, English article); Wikidata and the article both carry the Liverpool point. Kept in the corpus, not drawn on the map | same files | Author, 2 Dec 2026 |
| Wrong Kannada label on Wikidata | Konark Sun Temple (Q752091) has the Kannada label of the Kalka–Shimla Railway | The Kannada label (and the same name among the Kannada names) is dropped where the query linker loads the gazetteer; no Kannada Wikipedia article gives a right label. No dev query linked differently | same files, `src/graph_retrieval/linker.py` | Author, 2 Dec 2026 |

## 10b. Linking queries to entities

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| The object linker's word pattern splits Hindi and Kannada words at their vowel signs | "जामा मस्जिद" became "ज म मस ज द" | The query linker uses its own normalisation that keeps letters and combining marks of every script; the object linker is left as is (it reads English museum fields) | `src/graph_retrieval/linker.py` | Rule, during the build (22 Nov 2026) |
| Very short aliases are ordinary words or abbreviations | "up" (Uttar Pradesh), "boy", "sen", "una" | Latin-script names under four letters are matched only when they are a place's main label (Goa, Leh, Diu) | same file | Rule, during the build, pending author review |
| One generic word is the whole name of four entities | "fort" | Never matched on its own ("Agra Fort" still matches) | same file | Rule, during the build, pending author review |
| Wikidata aliases repeat a broader entity's label | "ಭಾರತ" (India) is an alias of Kochi, Kollam and Agra; Kollam also has "ಕೇರಳ" | A name that is some entity's main label links only to that entity | `src/graph_retrieval/linker.py` | Rule, during the build (2 Dec 2026), pending author review |
| Fuzzy matching swapped a direction | "Eastern Ganga dynasty" matched the Western Ganga dynasty (not in the gazetteer itself) | A fuzzy match must name the same directions as the query | same file | Rule, during the build, pending author review |
| One polity, several heads | "Chandela dynasty" fuzzy-matched Chandel district; Wikidata names it "Chandela Empire" | Names ending in dynasty, empire or kingdom are also known by the other two heads (exact matching only, never fuzzy) | same file | Rule, during the build, pending author review |
| Numbered sites | "Manibhadresvara Siva Temple – I" never matched "Manibhadresvara Siva Temple" | A trailing "– I" to "– X" is dropped from the name | same file | Rule, during the build, pending author review |

## 10d. Region and period seeds (decision 0039)

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Region and period phrases link to nothing; "India" links to Q668, the largest hub | "North-East India inscriptions coins 1800-1947" seeded with Q668 only | Regions seed their Wikidata member states (P527), periods seed century nodes, Q668 is never a seed | `src/graph_retrieval/region_period.py` | Author, 2 Dec 2026 (approach); rules below during the build |
| Wikidata has no Kannada label for West India (Q1151567) or Central India (Q29024970) | "ಪಶ್ಚಿಮ ಭಾರತ", "ಮಧ್ಯ ಭಾರತ" in dev queries | Both added as forms, built like the other Kannada region labels | same file (`EXTRA_FORMS`) | Rule, during the build (2 Dec 2026), pending author review |
| Kannada joins case endings to the word | "ಮಧ್ಯ ಭಾರತದ" | A Kannada form may run on in Kannada letters | same file | Rule, during the build, pending author review |
| "East India" is also the start of "East India Company" | "East India Company records" | Not matched as the region | same file | Rule, during the build, pending author review |
| Wikidata's member lists have quirks | West India lists Karnataka; North India lists West Bengal, Maharashtra and Goa | Taken as Wikidata states them, not edited | `data/raw/regions_v1/` | Rule, during the build, pending author review |
| "before 600 CE" has no lower bound | "pre-600 CE forts" | Every earlier century node in the graph is a seed | same file | Rule, during the build, pending author review |

## 10c. Text seen while building search

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Some Wikipedia extracts keep section-heading markup | "== Location ==" inside the Chennakeshava Temple article | Hidden in search snippets only; the records are unchanged until the week-5 cleaning, where the markup is to be removed from the text | `server/keyword.py` | Rule, during the build (22 Nov 2026), pending author review |

## 11. Checks waiting for the author

- Link check: `results/linking/link_check_sample_v1.csv` (199 links, `correct` column): closed by the author on 2 Dec
  2026 at 121 checked rows. Layers 2 and 3 are nearly all checked; layer 1 (links the museums give themselves) was not
  checked and is reported as source-asserted, with no precision estimate. Precision with Wilson intervals over the
  checked rows: `results/linking/link_check_v1.md` (`src/corpus/link_check.py`).
- Coverage-audit lists: the rules in section 12, and a spot check of parsed rows against the PDFs.

## 11b. Scope samples and hand scans, checked 2 Dec 2026

The author checked the 50-entity drift sample of neighbours (`results/probes/neighbour_select_v1.md`) and the
50-entity class-list sample (`results/probes/class_list_sample_v1.md`); the entities flagged were looked up on
Wikidata (country, location, class, description) the same day.

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| A shopping centre passed as a built structure | World Trade Park, Jaipur (Q24907234, class shopping center) | Class Q11315 "shopping center" added to the excluded classes; the entity leaves at the next corpus build (the v1 snapshot is not rebuilt for it) | `src/corpus/neighbour_select.py` | Author, 2 Dec 2026 |
| An Indian manuscript held abroad, with no country statement | Victoria and Albert Akbarnama (Q105762623), V&A, London | Kept: the manuscript class was added for items like this | this note | Author, 2 Dec 2026 |
| A dynasty with no country statement, partly outside present-day India | Karnat Dynasty (Q12418527), Mithila | Kept; its tie to India runs through Mithila (north Bihar) | this note | Author, 2 Dec 2026 |
| A person with no country statement | Maham Begum (Q15391482) | Kept; her tie to India runs through the Mughal Empire | this note | Author, 2 Dec 2026 |
| A modern temple | Birla Mandir, Jaipur (Q4916529); Agroha Dham (Q4694243) in the class-list sample | Kept as modern; the class list already includes modern temples. No modern tag exists in the records yet | this note | Author, 2 Dec 2026 |
| Class-list sample | 8 names that looked uncertain (Julfa Mata Temple, Church of Our Lady of the Snows, and others) | None: every one has country India and a place in India on Wikidata | this note | Author, 2 Dec 2026 |
| Hand-scan rows pending review | `people_scan.csv` (Goethe, Catherine of Valois removed), `style_scan.csv` (global styles removed, Buddhist, Greco-Buddhist and rock-cut kept) | Confirmed | the two files ("confirmed by author 2026-12-02") | Author, 2 Dec 2026 |

## 14. Where a community lies (decision 0035)

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Some communities' places spread across the country, so a median point would sit where none of them is | The "Chennai" community holds Indo-Saracenic buildings across India | A centre only when the middle half of latitudes and longitudes each spans 3 degrees or less, with at least 3 placed | `src/explorer/build.py`, `results/explorer/explorer_v1.json` | Rule, during the build, pending author review |

## 13. Photographs of entities (decision 0034)

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Some Commons file names are so long that 50 in one request exceed the URL limit | Tuti-nama page scans, over 150 characters each | Requests batched by URL length as well as count | `src/explorer/commons_images.py` | Rule, during the build, pending author review |
| Two files have a licence name but no licence link | see `results/explorer/entity_images_v1.json`, "licence without a link" | Left out, so every shown photograph can link its licence | same report | Rule, during the build, pending author review |
| Commons artist fields hold HTML, talk-page links and long personal notes | "Timothy A. Gonsalves. Feel free to use my photos, but please mention me..." | The credit shows the name; the full field is kept as `artist_note` | `entity_images.jsonl.gz` | Rule, during the build, pending author review |
| Documents "about" a hub would borrow the hub's photograph and place | The Imperial Gazetteer volumes are about India (Q668) | A hub never lends a document its photograph or place | `server/components.py`, `picture()`, `portrait()` | Rule, during the build, pending author review |

## 12. Coverage-audit lists (decision 0032)

Found while parsing the official lists into rows (`src/coverage_audit/lists.py`); every difference from a list's
own figures is in `results/coverage_audit/lists_v1.md`.

| Found | Example | Change | Recorded in | Decided by |
| --- | --- | --- | --- | --- |
| Madhya Pradesh's live list page returns 404 | `archaeology.mp.gov.in/en-us/Monuments/Protected-Monuments`, 23 Nov 2026 | The Internet Archive copy of 20 Oct 2021 is the version used (497 rows) | `data/raw/coverage_audit_v1/manifest.json` | Author (0032) |
| The ASI list spells a state and two circles differently on different pages | "N.C.T. of Delhi" against "N.C.T. Delhi"; "Jabalpur", "Raiganj" without "Circle" | The page-1 summary's spelling is used throughout | `ASI_STATE_SPELLING`, `ASI_CIRCLE_SPELLING` in the parser | Rule, during parsing, pending author review |
| One ASI entry runs over three pages | Fatehpur Sikri (Agra Circle 33), pages 110-112 | Text without a serial number joins the entry above it | parser | Rule, during parsing, pending author review |
| The Karnataka PDF prints Mandya's section twice | Pages 14-18 and 32-36, same 31 entries | The second copy is dropped (31 entries) | `lists_v1.md`, "repeated entries dropped" | Rule, during parsing, pending author review |
| One Karnataka district heading has no "DISTRICT" | "CHIKKABALLAPURA", page 52 | An all-capitals line opening a table counts as a heading | parser | Rule, during parsing, pending author review |
| Karnataka district names are spelled differently in the itemised pages and the summary | Belagam / Belgaum, Bijapur / Vijayapura, Gulbarga / Kalaburgi, Yadgiri / Yadagiri | A spelling map, used only to compare counts | `KA_SUMMARY_NAME` in the parser | Rule, during parsing, pending author review |
| Some monuments on an official list, and on Wikipedia's list page, have no Wikidata item with their code | S-MP-455 "Bawdi, Inside Hospital", Datia; S-MP-490 "Sefti Wall, Orchha"; two Tamil Nadu ASI entries | Matched as none, the search trail in the sheet | `results/coverage_audit/match_sheet_v1.csv`, `searched` | Author (matching, 24 Nov 2026) |
| Wikidata's ASI codes (P1371) follow two numbering schemes, so one code can name different monuments | cov263 (Haryana), cov283 (Odisha: N-OR-26 is Jagdiswaraswami temple, Q97147592) | Matched as none, the clash noted | same sheet, `notes` | Author (matching) |
| An item carrying a monument's code can be the village or locality, not the monument | cov085 Chikkajala (Q5097447); cov213 Madan Mahal (Q17058399, the Jabalpur locality) | Matched as none: no item for the site itself | same sheet, `notes` | Author (matching) |
| One item stands for a fort but not for the other monuments listed inside it | Srirangapatna Fort (Q97096752): the moat kept, the palace of Mir Sadiq and Tuppada-Kola none | Matched one, none for the others | same sheet | Author (matching, after the automatic check flagged it) |
| Karnataka's itemised list has 47 fewer entries than its own summary (797 against 844) | Yadgiri: 55 listed, 101 in the summary; Kolar: serials 2, 3, 4 and 14 not printed | Not changed: the listed entries are the sampling frame, and the shortfall is reported | `lists_v1.md` | Pending author review |
| UNESCO's India page lists an ongoing nomination beside the inscribed elements | Henna (2026, ongoing) | Only the 16 inscribed elements are taken, as the page states | `lists_v1.md`, "elements inscribed" | Rule, during parsing, pending author review |
| One inscribed element is shared by several countries | Nawrouz (2024, with India among the submitting states) | Kept: it is on India's list | `unesco_ich_india.csv` | Rule, during parsing, pending author review |
| A Karnataka entry has a serial number but no name | Bagalkot 18 (Nagar, page 71) | Kept with an empty name; left out of the sample unless the author names it | `lists_v1.md`, "entries with a serial but no name" | Pending author review |

