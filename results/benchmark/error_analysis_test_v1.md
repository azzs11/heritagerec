# Where the graph lens wins and loses (test, exploratory)

Generated 2026-12-04 by `src/benchmark/error_analysis.py`; do not edit by hand. Post hoc: not part of the frozen analysis plan. Graph run `ppr_rp_hub0_test_v1` against `bm25_test_v1` on NDCG@10, every scored query. Groups follow fixed rules applied in order (see the module).

## Outcome by group

| Outcome | no seeds | off graph | far | crowded | near | Total |
| --- | --- | --- | --- | --- | --- | --- |
| graph loses | 9 | 0 | 25 | 55 | 8 | 97 |
| tie | 2 | 0 | 0 | 0 | 3 | 5 |
| graph wins | 0 | 0 | 8 | 34 | 14 | 56 |

| Group | Queries | Graph NDCG@10 | BM25 NDCG@10 | Mean difference |
| --- | --- | --- | --- | --- |
| no seeds | 11 | 0.000 | 0.363 | -0.363 |
| far | 33 | 0.242 | 0.418 | -0.176 |
| crowded | 89 | 0.349 | 0.448 | -0.099 |
| near | 25 | 0.664 | 0.512 | +0.152 |

Where a relevant document is within 2 steps, the median number of documents at least as close to the seeds is 1850.

## Case studies (chosen by rule: the largest difference in each group and direction)

### q048: largest loss, no seeds

*Chaitanya Mahaprabhu and the Gaudiya Vaishnava tradition in Bengal* (en, entity). Graph 0.000, BM25 0.775 (-0.775). Seeds (0): none.

- Graph top 3: nothing returned
- BM25 top 3: Kulia Pat Temple (grade 2); Jagannath Temple, Puri (grade 2); Madhvacharya (grade 1)

### q091: largest loss, far

*South Indian music in the colonial period 1800-1947: instruments and patronage* (en, concept). Graph 0.000, BM25 0.574 (-0.574). Seeds (8): Andhra Pradesh, Karnataka, Kerala, Tamil Nadu, Puducherry, Telangana, 19th century, 20th century.

Relevant documents 2, joined to the graph 2; nearest 3 steps.

- Graph top 3: Kameeswarar temple (grade 0); Vadukeeswarar temple (grade 0); Nithyakalyana Perumal Temple, Karaikal (grade 0)
- BM25 top 3: Carnatic music (grade 2); Khyal (grade 0); Kuchipudi (grade 1)

### q042: largest win, far

*South Indian textiles and crafts 1200-1550 CE Vijayanagara Empire techniques and cultural significance* (en, entity). Graph 0.767, BM25 0.231 (+0.537). Seeds (11): Andhra Pradesh, Karnataka, Kerala, Tamil Nadu, Vijayanagara Empire, Puducherry, Telangana, 13th century ....

Relevant documents 1, joined to the graph 1; nearest 4 steps.

- Graph top 3: Panel from a jewelry casket: Krishna slays Putana (grade 1); Dagger (Katar) with Sheath (grade 1); Dagger (Katar) (grade 1)
- BM25 top 3: Bagru print (grade 0); Dravidian architecture (grade 1); Zayn al-Abidin the Great (grade 0)

### q147: largest loss, crowded

*What were the major religious festivals, seasonal rituals, and sacred artifacts in western India between 600-1200 CE, including historical examples from Hindu, Jain, and Buddhist traditions?* (en, complex). Graph 0.043, BM25 0.679 (-0.636). Seeds (11): Gujarat, Goa, Karnataka, Maharashtra, Rajasthan, 10th century, 11th century, 12th century ....

Relevant documents 3, joined to the graph 3; nearest 1 step; 1837 documents as close.

- Graph top 3: The Good Shepherd (grade 0); Bedspread (grade 0); Spread with floral medallion pattern (grade 0)
- BM25 top 3: Kumbh Mela (grade 1); Maghe Sankranti (grade 1); Odissi (grade 1)

### q071: largest win, crowded

*Mughal architecture 1550-1800* (en, entity). Graph 0.746, BM25 0.177 (+0.569). Seeds (4): Mughal architecture, 16th century, 17th century, 18th century.

Relevant documents 28, joined to the graph 28; nearest 1 step; 4049 documents as close.

- Graph top 3: Ruins of the palace and mosque at Fatehpur Sikri, Uttar Pradesh. Coloured etching by William Hodges, 1785. (grade 2); Atala mosque at Jaunpur, Uttar Pradesh. Coloured etching by William Hodges, 1786. (grade 1); Futtypore Sikri—Two of the Marbled Screens in the Tomb of Sheik Selim Chisti (grade 2)
- BM25 top 3: Shah Mir dynasty (grade 0); Maharaja of Kotah Listening to Music and Watching Dancers (grade 1); Imperial gazetteer of India .. (grade 0)

### t031: largest loss, near

*Narasimha Jharni history and features* (en, simple). Graph 0.418, BM25 0.916 (-0.498). Seeds (1): Narasimha Jharni.

Relevant documents 2, joined to the graph 2; nearest 1 step; 1 documents as close.

- Graph top 3: Narasimha Jharni (grade 3)
- BM25 top 3: Narasimha Jharni (grade 3); Narasimha Temple, Puri (grade 1); Sri Lakshmi Narasimha Temple, Thalassery (grade 1)

### t013: largest win, near

*What is the historical and cultural significance of Adi Annamalaiyar Temple and its role in Indian heritage, including architectural details and archaeological insights?* (en, complex). Graph 0.768, BM25 0.000 (+0.768). Seeds (1): అరుణాచలం దేవాలయం.

Relevant documents 5, joined to the graph 5; nearest 1 step; 3 documents as close.

- Graph top 3: ಅರುಣಾಚಲೇಶ್ವರ ದೇವಸ್ಥಾನ (grade 3); अरुणाचलेश्वर मन्दिर (grade 2); Arunachalesvara Temple (grade 3)
- BM25 top 3: Chamatkarji (grade 0); Aundha Nagnath Temple (grade 0); Salimgarh Fort (grade 0)
