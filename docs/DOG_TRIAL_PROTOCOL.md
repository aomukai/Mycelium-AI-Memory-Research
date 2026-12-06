# Dogs memory pilot — 2026-09-26

Source: the operator's report about ココア and ミルク, followed by March 15 as
their shared birthday. Thirteen manually segmented memories, human topic tags,
explicit association links. Event dates are unknown/partial and are not invented.
The age statement is anchored to the session's reported date. No birth year is
stored as a supplied fact. Learned state remains exact positional byte recall.

Ten fixed queries: eight answerable, one unknown breeder name, one unknown exact
death date (year known). Evaluation-only required IDs and answer rubrics are never
passed to the retriever or learned-memory answer condition. Retrieval reads only
tags/links and selected learned blobs. Direct evidence is explicitly an oracle
control; no-memory and metadata-only are absence controls. All conditions use the
same frozen cached LFM2.5-230M on CPU, one thread, greedy decoding, 64 output tokens,
480-second batch cap, no online core learning or automatic retries.

Run 002 retained its original interface: a detailed system instruction and JSON
question/evidence wrapper. It answered every condition with “Not provided”,
including direct supplied answers. A separate three-case diagnostic established
that short plain-English evidence produces a correct breed answer with either
English or Japanese names. That localizes a core-interface sensitivity; it does
not isolate formatting from instruction verbosity or establish general ability.

Run 003 is one explicit versioned comparison using short plain-text evidence and
a shorter general instruction. Same fixture, queries, tags, links, training and
retrieval budget. Both original and revised raw answers remain available. No
retrieval tuning, cherry-picked regrading, new trials until success, or claims of
out-of-sample performance. This is a small development pilot, not a blinded
benchmark. Manual answer review must flag errors/additions as well as abstention.

Relevant evidence coverage excludes the unanswerable breeder-name query from its
denominator. The death-date query requires finding the known death-year record,
even though the answer to the requested exact date must remain unknown. Answer
accuracy and evidence coverage are distinct. An appropriate unknown answer does
not prove the correct record was retrieved.
