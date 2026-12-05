# R7 selective repair ledger

## F-R7-001 — NPZ metadata reader shadowing
Revision 458309710a128c8cd4d5334a1b67b4b08ecaefa7, scoped run 47552860336: 12 failed, 63 passed. Reproducer: tests/test_workstation.py::test_all_14_gallery. All 12 failures stem from the same integration defect in _load_run: the variable holding the semantic project was rebound to the NpzFile, then indexed with "model". Earliest invalidated phase: INTEGRATE (workspace publication/reading).
Repair: preserve project metadata separately from archive_data; legacy metadata fingerprints use their original canonical persisted input, not newly added defaults. Do not waive dtype, shape, masks, compression, hashes or publication-before-validation gates. Re-run full scoped suite including SDK, CLI, worker, property/mutation, interrupted publication, tamper tests. Status: VERIFIED on 7e1abd5e379040c1935ddcec1210a8035e21333a; scoped run 47552994732, 75 passed, 3 warnings.
