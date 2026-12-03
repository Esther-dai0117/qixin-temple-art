# 棲心聖境｜老和尚 3D 樣段

本目錄包含「棲心聖境」全寺遊覽與行持樣段的程式。

## 目錄說明

- `index.html` — 老和尚與行持樣段入口
- `landscape.html` — 全寺古樹與石徑樣段，從石橋步行至大雄寶殿前，支援停留、繼續與半速，並可切換男居士、女居士或老和尚。點殿前香爐或「殿前點香」，空爐一次插上三炷香
- `lib/` — 本地化的 Three.js 及擴展庫（離線可用）
- `../characters/elder/3d/elder.glb` — 老和尚 3D 模型
- `../characters/laypeople/3d/man.glb`、`woman.glb` — 男、女居士的 3D 步行模型，可用 `blender --background --python tools/build-laypeople.py` 重建

## 已實現功能

1. **真 3D 場景**（Three.js）
2. **老和尚真 3D 轉身** — 模型 Y 軸旋轉，非貼圖旋轉
3. **香爐空爐邏輯** — 點香前 0 根香，點香後一次三炷
4. **12 個隨機相遇點** — 標定山門、石拱橋、溪岸、放生池、鐘樓、大雄寶殿、配殿廊院、僧舍客堂、古樹平台、塔林、藏經閣、後院
5. **石徑樣段** — 比例、落腳、光影

## 運行方式

```bash
python3 -m http.server 8777 --bind 127.0.0.1
```

從倉庫根目錄啟動後，打開 `http://127.0.0.1:8777/app/`，選「全寺 3D 遊覽」。
全寺樣段的 Three.js、角色和場景模型均取自本機檔案，由本機伺服器提供。

## 技術棧

- Three.js 0.160.0（本地化，離線可用）
- GLTFLoader 載入 GLB 模型
- OrbitControls（單指旋轉、雙指縮放）
