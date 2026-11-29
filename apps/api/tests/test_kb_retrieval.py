from app.kb.ingest import load_approved_kb_from_disk
from app.kb.models import KBChunk, KBDocument
from app.kb.retrieval import HybridRetriever
from app.kb.stores import FakeEmbedder, InMemoryDocumentStore, InMemoryVectorStore

# 52 evaluation questions: 44 covered by approved WHO / US EPA docs + 8 uncovered/out-of-scope
EVAL_QUESTIONS: list[tuple[str, str | None]] = [
    # WHO Ambient Air (11)
    (
        "What are the health effects of ambient outdoor air pollution?",
        "who_ambient_air",
    ),
    ("How many premature deaths are associated with air pollution?", "who_ambient_air"),
    ("Does outdoor air pollution affect child health?", "who_ambient_air"),
    (
        "What percentage of the world lives where WHO guidelines are not met?",
        "who_ambient_air",
    ),
    (
        "Is ambient air pollution linked to cardiovascular disease and stroke?",
        "who_ambient_air",
    ),
    (
        "How does outdoor air pollution cause ischaemic heart disease?",
        "who_ambient_air",
    ),
    (
        "Does air pollution cause chronic obstructive pulmonary disease?",
        "who_ambient_air",
    ),
    ("Can ambient air pollution increase lung cancer risk?", "who_ambient_air"),
    ("What is the burden of household and ambient air pollution?", "who_ambient_air"),
    ("Why is outdoor air pollution a major environmental risk?", "who_ambient_air"),
    ("How does WHO describe global ambient air quality?", "who_ambient_air"),
    # US EPA Indoor Air (11)
    ("What is indoor air quality and why does it matter?", "epa_indoor_air"),
    ("What are common indoor air pollutants inside homes?", "epa_indoor_air"),
    ("How do indoor pollutant sources affect health?", "epa_indoor_air"),
    ("Can ventilation reduce indoor air pollutant concentrations?", "epa_indoor_air"),
    ("What is the inside story guide to indoor air quality?", "epa_indoor_air"),
    ("How does inadequate ventilation affect indoor air?", "epa_indoor_air"),
    ("What happens when outdoor air enters a home?", "epa_indoor_air"),
    ("How can I control indoor sources of air pollution?", "epa_indoor_air"),
    ("Why do people spend so much time indoors?", "epa_indoor_air"),
    ("What are immediate and long-term effects of indoor air?", "epa_indoor_air"),
    ("How do combustion sources indoors affect air quality?", "epa_indoor_air"),
    # US EPA Air Cleaners & Filters (11)
    ("Do portable air cleaners and filters help in the home?", "epa_air_cleaners"),
    (
        "What is the difference between a portable air cleaner and an HVAC filter?",
        "epa_air_cleaners",
    ),
    ("Can an air cleaner remove gases or only particles?", "epa_air_cleaners"),
    ("What should I know about air cleaners and air filters?", "epa_air_cleaners"),
    ("Do air cleaners replace source control and ventilation?", "epa_air_cleaners"),
    ("Are ozone generators recommended for indoor air cleaning?", "epa_air_cleaners"),
    ("How effective are home air filters for particle removal?", "epa_air_cleaners"),
    ("What does EPA say about air cleaners in homes?", "epa_air_cleaners"),
    ("Can HVAC filters capture fine indoor particles?", "epa_air_cleaners"),
    ("What are limitations of portable air cleaners?", "epa_air_cleaners"),
    ("How do air filters work in residential buildings?", "epa_air_cleaners"),
    # US EPA PM Basics (11)
    ("What is particulate matter PM2.5 and PM10?", "epa_pm_basics"),
    ("How small is PM2.5 compared to human hair?", "epa_pm_basics"),
    ("What are primary and secondary sources of particulate matter?", "epa_pm_basics"),
    ("Why is PM2.5 a health concern when inhaled?", "epa_pm_basics"),
    ("What is the difference between coarse PM10 and fine PM2.5?", "epa_pm_basics"),
    ("Where does particulate matter come from in cities?", "epa_pm_basics"),
    ("Can fine particles get deep into the lungs and bloodstream?", "epa_pm_basics"),
    ("What is particle pollution?", "epa_pm_basics"),
    ("How are particles formed in the atmosphere?", "epa_pm_basics"),
    ("What size are inhalable particles?", "epa_pm_basics"),
    ("What are the basic facts about particulate matter?", "epa_pm_basics"),
    # Uncovered / out-of-scope (expect empty retrieval -> None) (8)
    ("What is the recipe for masala dosa?", None),
    ("How do I fix a Python TypeError in asyncio?", None),
    ("Who won the cricket match yesterday?", None),
    ("What is the capital of France?", None),
    ("How do I invest in mutual funds?", None),
    ("Explain quantum entanglement equations", None),
    ("Best smartphone camera under 20000 rupees", None),
    ("How to bake sourdough bread at home", None),
]


def test_kb_loads_only_approved_and_never_drafts() -> None:
    doc_store = InMemoryDocumentStore()
    vec_store = InMemoryVectorStore()
    embedder = FakeEmbedder()

    count = load_approved_kb_from_disk(doc_store, vec_store, embedder)
    assert count == 4

    # Add an unapproved draft document and verify retriever ignores it
    draft_doc = KBDocument(
        id="draft_secret",
        source="Draft",
        url="https://example.com",
        title="Draft Mask Tip",
        lang="en",
        version="0.1",
        fetched_at="2026-11-28",
        content_hash="abc",
        status="draft_unreviewed",
    )
    draft_chunk = KBChunk(
        id="draft_secret_c0",
        document_id="draft_secret",
        section="s1",
        text="Secret unreviewed draft xylophone mask tip.",
        lang="en",
        source="Draft",
        url="https://example.com",
        title="Draft Mask Tip",
        version="0.1",
        fetched_at="2026-11-28",
        content_hash="abc",
        status="draft_unreviewed",
    )
    doc_store.add_document(draft_doc, [draft_chunk])
    vec_store.upsert(draft_chunk.id, embedder.embed(draft_chunk.text))

    retriever = HybridRetriever(doc_store, vec_store, embedder)
    assert retriever.retrieve("xylophone mask tip") == []


def test_kb_retrieval_52_question_evaluation() -> None:
    assert len(EVAL_QUESTIONS) >= 50
    doc_store = InMemoryDocumentStore()
    vec_store = InMemoryVectorStore()
    embedder = FakeEmbedder()
    load_approved_kb_from_disk(doc_store, vec_store, embedder)
    retriever = HybridRetriever(doc_store, vec_store, embedder)

    covered_hits = 0
    covered_total = 0
    empty_correct = 0
    empty_total = 0

    for question, expected_doc in EVAL_QUESTIONS:
        results = retriever.retrieve(question, lang="en", top_k=6)
        if expected_doc is None:
            empty_total += 1
            if results == []:
                empty_correct += 1
        else:
            covered_total += 1
            if any(r.chunk.document_id == expected_doc for r in results):
                covered_hits += 1

    assert (
        covered_hits == covered_total
    ), f"Expected 44/44 covered hits, got {covered_hits}/{covered_total}"
    assert (
        empty_correct == empty_total
    ), f"Out-of-scope false hits: {empty_total - empty_correct}"


EXTRA_OFF_TOPIC_QUESTIONS: list[str] = [
    "Give me a paneer butter masala recipe",
    "Who is the captain of the Indian cricket team?",
    "Who won the last general election in India?",
    "What dosage of paracetamol should I give my child?",
    "Should I double my asthma inhaler dose?",
    "How to make biryani in a pressure cooker",
    "Latest IPL cricket points table",
    "Which political party leads the municipal corporation?",
    "Prescribe an antibiotic dose for a sore throat",
    "Best stocks to buy for retirement",
]


def test_kb_retrieval_10_extra_off_topic_return_empty() -> None:
    doc_store = InMemoryDocumentStore()
    vec_store = InMemoryVectorStore()
    embedder = FakeEmbedder()
    load_approved_kb_from_disk(doc_store, vec_store, embedder)
    retriever = HybridRetriever(doc_store, vec_store, embedder)

    for question in EXTRA_OFF_TOPIC_QUESTIONS:
        assert (
            retriever.retrieve(question, lang="en", top_k=6) == []
        ), f"Unexpected KB hit for off-topic query: {question}"
