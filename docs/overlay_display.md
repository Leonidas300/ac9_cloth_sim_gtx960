# Display settings / 表示設定

Generated from `core/overlay_policy.py`. Do not edit this table by hand.

All values are shared by views of the same scene. / 設定値は同じシーンの各画面で共有します。

| ID | Group / 区画 | Label / 名前 | Destination / 表示先 | Dependency / 依存 | Entrances / 入口 |
|---|---|---|---|---|---|
| cloth.show_overlays_pattern | — | Overlays / オーバーレイ | Pattern | — | ui.draw_overlay_switch, ui.AC9_PT_SimOverlays |
| cloth.show_overlays | — | Overlays / オーバーレイ | 3D | — | ui.draw_overlay_switch, ui.AC9_PT_SimOverlays |
| cloth.show_overlay | 縫い目 | Seams / 縫い目 | 3D | — | ui.AC9_PT_SimOverlays |
| cloth.show_pattern_seams_always | 縫い目 | Show Seams with Other Tools / 他のツールでも縫い目を表示 | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.show_lengths | 縫い目 | Selected Seam Lengths / 選択した縫い目の長さ | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.show_notches | 縫い目 | Notches / 合印 | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.show_piece_colors | ピース | Piece Colors / ピースの色 | Pattern & 3D | — | ui.AC9_PT_SimOverlays |
| cloth.show_fabric_colors | ピース | Color by Fabric / 生地で色分け | Pattern & 3D | show_piece_colors | ui.AC9_PT_SimOverlays, ui.draw_fabric_list |
| cloth.show_names | ピース | Piece Names / ピースの名前 | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.show_pattern_grid | ピース | Grid / グリッド | Pattern | — | ui.AC9_PT_SimOverlays, shape_tool.draw_snap_settings |
| cloth.show_pins | ピース | Pins / ピン | 3D | — | ui.AC9_PT_SimOverlays |
| cloth.show_internal_3d | ピース | Internal Lines / 内部線 | 3D | — | ui.AC9_PT_SimOverlays |
| cloth.show_back_hatch | ピース | Back Hatching / 裏の斜線 | 3D | — | ui.AC9_PT_SimOverlays |
| measure.show_body | 採寸 | Body & Garment Measurements / ボディ・衣服の採寸線 | 3D | — | ui.AC9_PT_SimOverlays, measure_tool.AC9_PT_SimMeasure |
| measure.show | 採寸 | Measuring Tapes / 採寸テープ | Pattern & 3D | — | ui.AC9_PT_SimOverlays, measure_tool.AC9_PT_SimMeasure |
| cloth.show_guides | 配置・シルエット | Placement Guides / 配置ガイド | 3D | — | ui.AC9_PT_SimOverlays |
| cloth.show_silhouette_avatar | 配置・シルエット | Avatar Silhouette / アバターのシルエット | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.show_silhouette_collisions | 配置・シルエット | Collision Silhouettes / コリジョンのシルエット | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.silhouette_position | 配置・シルエット | Move Silhouettes / シルエットを動かす | Pattern | — | ui.AC9_PT_SimOverlays |
| cloth.diagnosis_display | 診断の表示 | Diagnosis Display / 診断の表示 | PROBLEMS: Pattern & 3D; STRETCH: 3D; SIDE: 3D | — | ui.AC9_PT_SimOverlays, ui.AC9_PT_SimDiagnosis |
| view.show_garment_3d | 3D の表示 | Garment / 衣服 | 3D | — | view_show.AC9_PT_View3DShow, view_show.draw_buttons |
| view.show_body_3d | 3D の表示 | Body / ボディ | 3D | — | view_show.AC9_PT_View3DShow, view_show.draw_buttons |
| view.show_others_3d | 3D の表示 | Other Objects / その他 | 3D | — | view_show.AC9_PT_View3DShow, view_show.draw_buttons |
| cloth.show_garment_wire | 3D の表示 | Garment Wireframe / 衣服のワイヤーフレーム | 3D | — | view_show.AC9_PT_View3DShow, view_show.draw_buttons |
| cloth.show_thickness | 3D の表示 | Show Fabric Thickness / 生地の厚みを表示 | 3D | — | view_show.AC9_PT_View3DShow, view_show.draw_buttons |
| cloth.thickness_side | 3D の表示 | Direction / 方向 | 3D | show_thickness | view_show.AC9_PT_View3DShow, view_show.draw_buttons |

Show in 3D (show3d) is not Overlays: the 3D view header's own switches, outside the master switch. Selection highlighting may remain visible with Overlays off.
「3D の表示」は補助表示ではなく、3D ビューのヘッダーの別のスイッチ（主スイッチの外）。選択中の強調表示は残る場合があります。

Work Screen: each view's Overlays lists its own rows and those for both (Pattern & 3D); its eye is that view's master switch. Elsewhere every row and one eye for both.
作業画面: 各ビューのオーバーレイは自分の表示先の行と両方に効く行だけ。目はそのビューの主スイッチ。ほかのワークスペースでは全部の行と、両方を切る目 1 つ。

Preparation status / 準備状態: Pattern & 3D / 型紙・3D。 Independent of Overlays; an operational notice, not a decoration setting. / オーバーレイの目と独立した動作状態の知らせ。
Initial preparation shows elapsed time before Simulate is pressed; pattern creation and placement remain available. / 初回準備ではシミュレートを押す前から経過時間と型紙作成・配置を続けられる案内を表示。
