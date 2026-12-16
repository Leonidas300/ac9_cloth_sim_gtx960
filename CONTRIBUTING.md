# Contributing to AC9 Cloth Sim

Thank you for helping. AC9 Cloth Sim is in alpha, and reports from people who use it are what we need most.

日本語は下にあります。

## Reporting a bug or asking for a feature

- Open an [issue](https://github.com/openfashion-labs/ac9_cloth_sim/issues/new/choose) with the Bug report or Feature request form.
- For a bug, include the add-on version, your Blender version, your GPU, and the log if the form asks for it.
- Questions about how to use the add-on are answered in the [docs](https://openfashion-labs.github.io/ac9_cloth_sim/). If the docs do not answer it, open an issue.
- Everything in an issue is public. Do not attach files you are not allowed to share (see below).

## Pull requests

Pull requests are welcome, for code and for the docs.

- Keep a pull request to one change, and say what it changes and why.
- Update the docs (`docs/en` and, if you can, `docs/ja`) when the behavior or the way of using something changes. If you write only one language, we add the other.
- The add-on is developed in a separate repository and copied here for each release. We may bring your change into the project ourselves instead of merging the pull request. When we do, your commits keep you as their author and the release notes thank you.

### What not to include

Do not include any of the following, in files, commit messages or the pull request description:

- credentials (tokens, passwords, keys) or personal data;
- material from your employer, your clients or anyone else that you are not allowed to publish;
- files larger than 50 MB. Open an issue first if a change needs large 3D assets.

## License of contributions

AC9 Cloth Sim is licensed under the [GNU General Public License v3.0 or later](LICENSE), with the additional permission written at the top of `LICENSE` (section 7 of the GPL: linking with the NVIDIA CUDA Runtime, NVRTC and libmathdx libraries bundled in warp-lang).

By sending a contribution, you agree that it is licensed under the same terms, including that additional permission. Only contribute work that you have the right to license this way.

`ac9_cloth_sim/solver/newton_patch/` is a modified copy of NVIDIA Newton under Apache-2.0. A change to a file there must also be noted at the top of that file, as its `NOTICE` asks.

---

# AC9 Cloth Sim への貢献

ご協力ありがとうございます。AC9 Cloth Sim は α版で、いちばん必要としているのは、使っている人からの報告です。

## 不具合の報告・要望

- [Issue](https://github.com/openfashion-labs/ac9_cloth_sim/issues/new/choose) を、不具合の報告か要望のフォームで作ってください。
- 不具合のときは、アドオンのバージョン・Blender のバージョン・GPU を書き、フォームが求めればログも付けてください。
- 使い方の質問は、[ドキュメント](https://openfashion-labs.github.io/ac9_cloth_sim/ja/)に答えがあります。ドキュメントで分からなければ Issue を作ってください。
- Issue に書いたものはすべて公開されます。共有してはいけないファイルは付けないでください（下を見てください）。

## プルリクエスト

コードにもドキュメントにも、プルリクエストを歓迎します。

- 1 つのプルリクエストには 1 つの変更だけを入れ、何を・なぜ変えるのかを書いてください。
- 振る舞いや使い方が変わるときは、ドキュメント（`docs/en`、できれば `docs/ja` も）を直してください。片方の言語だけで書いてもらえれば、もう片方はこちらで足します。
- アドオンは別のリポジトリで開発し、版ごとにここへ写しています。そのため、プルリクエストをマージせずに、こちらで変更を取り込むことがあります。その場合も、コミットの作者はあなたのまま残し、更新履歴でお礼を書きます。

### 入れてはいけないもの

ファイル・コミットメッセージ・プルリクエストの説明のどこにも、次のものを入れないでください。

- 認証情報（トークン・パスワード・鍵）や個人情報
- 勤め先・取引先など、公開してよいと許されていない資料
- 50 MB を超えるファイル（大きな 3D データが要る変更は、先に Issue で相談してください）

## 貢献のライセンス

AC9 Cloth Sim のライセンスは [GNU General Public License v3.0 以降](LICENSE)で、`LICENSE` の冒頭に書いた追加の許可（GPL 第 7 条: warp-lang に同梱の NVIDIA CUDA Runtime・NVRTC・libmathdx とのリンク）が付いています。

貢献を送ると、その貢献が同じ条件（この追加の許可を含む）でライセンスされることに同意したことになります。この条件でライセンスする権利のあるものだけを送ってください。

`ac9_cloth_sim/solver/newton_patch/` は Apache-2.0 の NVIDIA Newton を変更した写しです。ここのファイルを変えるときは、そのフォルダの `NOTICE` のとおり、ファイルの先頭にも変更を書いてください。
