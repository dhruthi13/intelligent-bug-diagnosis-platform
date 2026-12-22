# M3.3 public remediation study

## What was verified

Four separate fixes in [more-itertools](https://github.com/more-itertools/more-itertools) include upstream regression tests. Each row links to the exact implementation and test diff. The [manifest](../backend/benchmarks/patches.json) records the parent SHA and both outcomes. For each pair the same test from the fixed revision ran against first the parent and then the patched library.

|Upstream test and patch|Parent|Patch|Technical review and expected action|
|---|---|---|---|
|[InterleaveEvenlyTests.test_no_iterables](https://github.com/more-itertools/more-itertools/commit/f51a53bfd2fe9504063a33ef5f4a73e30d82d0e2)|IndexError|Pass|Empty dimensions were indexed. Guard before indexing and yield nothing for either form of the empty input.|
|[BucketTests.test_falsey_validator_is_honoured](https://github.com/more-itertools/more-itertools/commit/67fcf640477c78605580f5ee703a54c73c1e7a8a)|AssertionError|Pass|Truth testing discarded a legitimate callback. Default only on None so a false-valued validator can reject a key.|
|[BucketTests.test_in_does_not_add_key](https://github.com/more-itertools/more-itertools/commit/2b8d5cddce4ea01f88a973551cd50479cf5fa45f)|AssertionError|Pass|Reading an absent bucket created a key. Use a non-mutating read and register only keys actually encountered.|
|[ChunkedEvenTests.test_zero_chunk_size](https://github.com/more-itertools/more-itertools/commit/fbd55137fe47b44f55190c3714c75f1b21bf834d)|ValueError|Pass|An invalid slice consumed input. Check size before reading, leaving the iterator untouched at zero.|

## Recommendation assessment

The [cases and rubric](../backend/benchmarks/remediation.py) paraphrase observed behavior and the expected contract. The first pass runs all five agents with no retrieval service. The second uses real MiniLM retrieval against four patch summaries in a disposable Chroma collection. All have the same component and different historical titles from the reports. The reference fix and SHA are withheld from the blind pass. No patch is inserted into the application database.

Review the public_patches section in the [recorded results](../backend/benchmarks/verification.json). Compare the leading guidance and the contract with the patch table above. The checks require technical action terms in the recommendation itself, a cause indicator in the leading hypothesis, the same relevant action after retrieval, exactly the intended cited ID with its resolution, an intact contract and a specific validation check. Each check passed on **4/4** reports. All four blind actions address the observed failure. The interleaving advice is less specific than the patch about guard placement, but covers empty bounds and the two required empty-input forms. It needs a developer to implement the guard.

Across the ten assisted recommendations there were **0 unsupported** under the rubric. Four proposed actions met the technical criteria, four evidence entries described the matching patch and two advised duplicate review. Repeated references are counted once per report for citation relevance. The unknown-symptom control separately returns insufficient evidence.

These are development regressions from a single project. The observations informed the rules. This small sample cannot estimate accuracy on unseen defects. The agent generated guidance only. The execution results verify upstream code, and do not demonstrate deployment or automatic repair by the platform.

## Reproduction

From backend with the project Python environment activated, use a disposable environment with Git and the cached encoder. Clone the upstream repository once, review the pinned sources and disable network access for execution. The replay uses temporary directories, isolated Python with site packages disabled and a timeout. Python isolation alone provides no OS security boundary. Use only the reviewed upstream checkout.

```powershell
git clone --no-checkout https://github.com/more-itertools/more-itertools.git "$env:TEMP/m33-itertools"
python -m benchmarks.patch_replay "$env:TEMP/m33-itertools"
python -m benchmarks.verify
python -m benchmarks.suite
```

The submission includes the measured manifest so the recommendation benchmark can run without cloning. The upstream repository and local databases are excluded.
