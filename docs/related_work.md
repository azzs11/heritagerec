# Related work, and where HeritageRec sits

A working note for the paper's related-work section, from a literature search on 4 December 2026. Each entry says
what the work does and how HeritageRec differs. Claims about other papers are taken from their abstracts and should
be checked against the full texts before they go into the paper.

## Retrieval benchmarks for Indian languages and Indian knowledge

| Work | What it is | How HeritageRec differs |
| --- | --- | --- |
| Hindi-BEIR (Acharya et al., arXiv 2408.09437) | Hindi retrieval benchmark: 15 datasets across general domains | Heritage domain; Kannada as well as Hindi and English; graded labels for graph and text systems on one corpus |
| IndicIRSuite (ACL 2024) | Machine-translated MS MARCO in 11 Indian languages, with ColBERT models | Native-language queries about Indian heritage; no translated documents in the corpus |
| MIRACL (Zhang et al., 2023) | Human-judged Wikipedia retrieval in 18 languages, Hindi among them | Wikipedia plus museum and archive records; Kannada; a knowledge graph over the same documents |
| IndicRAGSuite (arXiv 2506.01615) | RAG benchmark built on MIRACL with native-language questions | Retrieval itself, with graph and text lenses compared under a frozen plan |
| Dhārā Bench (arXiv 2611.03196) and its KG companion (arXiv 2611.14050) | Evidence retrieval over Indian knowledge-system texts (325 questions, 60,121 chunks); an LLM-extracted, ontology-guided KG compared with single-vector retrieval | Material heritage (sites, monuments, objects) rather than scripture and verse; a curated Wikidata graph, not an extracted one; queries in three languages; coverage bias measured |
| SANSKRITI (ACL Findings 2025), IndQA, DRISHTIKON (EMNLP 2025), IndicVisionBench | Question-answering and visual QA benchmarks of knowledge about Indian culture | These test what models know; HeritageRec tests what retrieval finds, with documents and relevance labels |

## Graph versus text retrieval

| Work | What it is | How HeritageRec differs |
| --- | --- | --- |
| KG augmentation vs RAG for cultural QA (arXiv 2609.18317) | Graph-based and text-based retrieval compared on LatamQA, with graphs built from Wikipedia | Indian heritage, three languages; the same Wikidata facts given to text and to graph (S10), so structure is isolated from information |
| HippoRAG (Gutiérrez et al., NeurIPS 2024) and HippoRAG 2 | Personalised PageRank over an extracted graph for multi-hop retrieval | PageRank over curated Wikidata facts, compared with text under pre-registered tests |
| CatRAG / "Breaking the Static Graph" (arXiv 2602.01965); an analysis of graph RAG (arXiv 2503.04338) | Hub bias: PageRank drains into high-degree nodes | HeritageRec measures the effect per query (error analysis) and turns it into a label-free predictor and router (decision 0046) |
| Structural analysis of graph-augmented retrieval on industrial KGs (arXiv 2606.06003) | Better embeddings do not fix questions that depend on structure; graphs do not uniformly beat flat retrieval | Agrees: the graph alone loses, helps in fusion and where its seeds are specific |

## Coverage, popularity and the long tail

| Work | What it is | How HeritageRec differs |
| --- | --- | --- |
| Wikidata content gaps review (arXiv 2505.16383); KB completion for long-tail entities (arXiv 2306.17472) | Wikidata's gaps and the sparsity of tail entities | Measured against official monument lists, then used to stratify retrieval results (decision 0031) |
| EntityQuestions (Sciavolino et al., EMNLP 2021) | Dense retrievers fail on rare entities | Results reported by coverage tier, with an interaction test between graph and text |

## Judging with LLMs

| Work | What it is | How HeritageRec uses it |
| --- | --- | --- |
| UMBRELA (Upadhyay et al., 2024) | An open reproduction of Bing's LLM relevance prompt | The judge's prompt follows it; agreement with people is measured on blind samples |
| Judging the judges (arXiv 2502.13908); historical IR with LLM labels (arXiv 2601.11874) | LLM labels against human labels, and system-ranking agreement | The human validation (S7) reports agreement per system, as these recommend |

## Query performance prediction and routing

| Work | What it is | How HeritageRec differs |
| --- | --- | --- |
| Clarity score (Cronen-Townsend, Zhou and Croft, SIGIR 2002); Carmel and Yom-Tov (2010) | Predicting query difficulty for text retrieval | A predictor for graph retrieval: the size of the seeds' neighbourhood |
| Adaptive-RAG (Jeong et al., NAACL 2024); RAGRouter-Bench (arXiv 2602.00296) | Routing queries between retrieval strategies with a trained classifier | One label-free number and one threshold fitted on development queries, applied to test once |

## What is new here, stated narrowly

1. A test collection for Indian heritage retrieval with queries in English, Hindi and Kannada, graded labels, and
   graph and text systems run on one corpus.
2. A controlled comparison of the same facts as graph structure and as text.
3. Results stratified by how well Wikidata covers the target, with the coverage measured against official lists.
4. Seed-neighbourhood size as a label-free predictor of when graph retrieval beats text, and a router built on it
   (post hoc, exploratory).

PageRank retrieval, reciprocal rank fusion, cross-encoders, LambdaMART and LLM judging are reused, and cited.
