---
dataset_info:
  features:
  - name: repo
    dtype: large_string
  - name: instance_id
    dtype: large_string
  - name: base_commit
    dtype: large_string
  - name: patch
    dtype: large_string
  - name: test_patch
    dtype: large_string
  - name: problem_statement
    dtype: large_string
  - name: hints_text
    dtype: large_string
  - name: created_at
    dtype: large_string
  - name: version
    dtype: large_string
  - name: PASS_TO_PASS
    list: large_string
  - name: FAIL_TO_PASS
    list: large_string
  - name: environment_setup_commit
    dtype: large_string
  - name: workload
    dtype: large_string
  - name: speedup
    dtype: float64
  - name: covering_tests
    list: large_string
  - name: test_cmd
    dtype: large_string
  - name: rebuild_cmd
    dtype: large_string
  - name: image_name
    dtype: large_string
  - name: single_thread_tests
    list: large_string
  splits:
  - name: test
    num_bytes: 3008185268
    num_examples: 498
  download_size: 298504857
  dataset_size: 3008185268
configs:
- config_name: default
  data_files:
  - split: test
    path: data/test-*
---
