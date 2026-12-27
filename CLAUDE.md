# CLAUDE.md

## コマンド

```console
$ uv sync                                          # 依存インストール
$ uv run wiki-guessur fetch                        # jawiki cirrussearch ダンプ取得（約8.2GB・冪等）
$ uv run wiki-guessur generate --seed 0            # コーパス生成（シード決定的）
$ uv run wiki-guessur eval --method formula --seed 0
$ uv run wiki-guessur eval --method gbdt --seed 0 --llm   # 要 GEMINI_API_KEY
$ uv run wiki-guessur compare --seeds 0..4         # 生成+全手法評価+集計を一括
$ uv run wiki-guessur diagnose --seeds 0..4
$ uv run wiki-guessur sweep --seeds 0..4
$ uv run wiki-guessur report
```

LightGBM は libomp を要求する。macOS で homebrew を使っていない環境では、`DYLD_LIBRARY_PATH` に libomp の lib ディレクトリを渡す（Nix なら `nix-shell -p llvmPackages.openmp` して `nix-build '<nixpkgs>' -A llvmPackages.openmp --no-out-link` の `/lib`）。`uv` 自体も Nix 経由なら `nix-shell -p uv --run "uv run ..."`。

## アーキテクチャの要点

- 唯一の設定ソースは `config.toml`（ダンプ版・生成パラメータ・LLM設定）。ダンプの版は変えない。頑健さ評価の変動要因はシードだけに絞る。
- 手法は `src/wiki_guessur/methods/` に1手法1ファイルで実装し、`fit` / `score` の2メソッドだけを公開する（詳細は「規約」）。

## データフロー

```
cirrussearch dump (cache/dump/{date}/)
        │  dump.iter_docs
        ▼
scan (cache/scan-{date}.jsonl)         ← generate.py: (title, incoming_links) のみ、シード非依存
        │  母集団の確定
        ▼
generate --seed N                      ← ダンプをもう1周し、正解本文とダミー候補(reservoir sampling)を収集
        ▼
corpora/seed-N/{queries,corpus}.jsonl
        │
        ▼
eval --method {formula,gbdt,...} [--llm] --seed N
        │  methods.get(method) で rank 関数を解決 → train/test 分割 → MRR計測 → (--llm時) 僅差ケースを再判定
        ▼
results/results.jsonl (1行1構成×シード)
        │
        ▼
report                                  → results/report.md（README Resultsの元データ）
```

`compare` は generate → eval（全構成×全シード）→ report を一括で回す。`diagnose` と `sweep` は corpora/ を読むだけで、ダンプへは戻らない。

## 規約

### 手法の実装

- 各手法は `src/wiki_guessur/methods/` に1ファイル1手法で置き、`methods/__init__.py` の `get(name)` で名前解決する。
- 手法は `fit(train_queries, corpus, tfidf)` と `score(title, candidate_ids, corpus, tfidf) -> {doc_id: score}` の2メソッドだけを公開する（スコアは高いほど正解らしい）。学習しない手法（formula・random・mention-*）は `fit` を何もせず通す。
- 数式手法の係数（`formula.py` の `W_*`）は初回生成でグリッドフィットした値に固定し、以後コードでは調整しない。調整する場合は係数を変えるのではなく、フィット根拠をdocstringに残した上で変える。

### 決定性

- 乱数はグローバルな RNG を共有しない。`generate.py` の `_query_rng(seed, key)` のように `hash(seed, キー)` から都度導出する。新しい乱択処理を足すときもこのパターンに従う。
- シードが同じなら出力が完全に決定的であることが頑健さ評価の前提。乱数の使い方を変える変更は決定性テスト（`tests/test_determinism.py`）で確認する。

### コード内コメント

- 「何をしているか」ではなく、判断の理由（なぜこの実装か・何を試して捨てたか）を書く。`formula.py` の係数固定の経緯や、`generate.py` の reservoir sampling の理由がその型。

### 特徴量

- 手法間で共有する特徴量抽出は `features.py` に置く。手法固有の重み付けは各 `methods/*.py` 側に置く。

## 検証手段

- `nix-shell -p uv --run "uv run pytest -q"` — シード決定性・係数フィットの回帰テスト
- MRR数値に影響する変更（`methods/*.py`・`generate.py`・`evaluate.py`）は、変更後に `uv run wiki-guessur eval --method {対象} --seed 0` を実行し、`results/report.md` の該当値と比較する
- LLM層（`methods/llm.py`）に触れた変更は `GEMINI_API_KEY` を設定し `--llm` 付きで1回実行し、レート制限・応答パースが壊れていないか確認する

## 保証

このツールが約束する振る舞いは、それを守るテストの直前に `# Guarantee: <英語の1文>` で書く。対象は契約面（CLI から観測可能な生成・評価・集計の振る舞い、README の Reproduce が約束する再現性）のみで、内部実装（`strip_definition`・`_query_rng` 等）のテストには付けない。ここに載っていない振る舞いは約束ではなく、予告なく変わりうる。保証は `docs/design-decisions.md` と同格であり、実装が食い違う場合は指摘対象である。

- 保証を足す・変える・廃止する前に、英文と日本語訳を Issue の保証節に置いて user の承認を受ける
- コメントを直したら `python3 .claude/scripts/guarantees.py list --write` で `docs/guarantees.md` を書き出し直す。手では直さない
- commit の前に `python3 .claude/scripts/guarantees.py changed` を実行し、承認に無い既存の約束が出たら user に聞く
