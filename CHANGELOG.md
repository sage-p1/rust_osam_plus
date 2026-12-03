# Changelog

## Unreleased

* Path OSAM+ round trips refill only their eviction paths: the part of a read path (or of a write's or flush's random dummy path) that is not on an eviction path is written back unchanged, minus the block that was read, as `ReadAndRm` does in the Concrete OSAM paper. Bandwidth and the set of buckets read and written are unchanged. This is the procedure that the paper's Z = 4 stash bound covers (Appendix `app:z4`). New `ObliviousStash::take_newest` and `write_back_in_place`; `read_from_stash` is removed.
* `oblivious_graph_bench` records `read_path_in_place=true` on the build line of encrypted runs; `launch_rust_tests.py --skip-existing` reruns encrypted OSAM+ (`multiwrite`) logs without it. BOSAM's encrypted logs are kept.
* Added `flush_multi_paths`: a public flush that also reads a random dummy path, so flushes and multi-path reads look identical to the server.
* sam-model: `SingleAccessMachine::flush_with_dummy_read` (default: `flush`); `PathOsamSam` implements it with `flush_multi_paths`, and OSAM+'s `ReadEvictedWrites` uses it for every flush. BOSAM's bounded writer and other pointers keep the plain `flush`.
* `oblivious_graph_bench` records `flush_dummy_read=true` on the build line of encrypted OSAM+ runs; `launch_rust_tests.py --skip-existing` reruns encrypted OSAM+ logs without it.
* `bench/make_paper_results.py`: one command that runs every experiment of the Concrete OSAM paper and writes its figures and tables; `bench/skew_experiment.py` and `bench/bandwidth_table.py` for the degree-skew and bandwidth tables.

## 0.2.0-pre.1 (February 11, 2024)

* Switched to lazy initialization
* Increased MSRV to 1.81

## 0.1.0 (October 7, 2024)

* Initial release