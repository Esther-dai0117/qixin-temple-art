# 棲心聖境｜老和尚 3D 樣段

本目錄包含「棲心聖境」全寺遊覽與行持樣段的程式。

## 目錄說明

- `index.html` — 預設進入全寺 3D。老和尚樣段使用 `?sample=1`，原有步態驗收使用 `?gait-review=1`
- `landscape.html` — 全寺 3D、六處行持與石徑。從「想去哪兒？」選擇大雄寶殿、放生池、鐘樓、禪堂、藏經閣或追思堂，初次從山門出發，之後從上一處行持地點續走。可停留觀景、繼續或直接抵達。原有「從石橋步行」仍可單獨試走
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

從倉庫根目錄啟動後，打開 `http://127.0.0.1:8777/app/`。
全寺樣段的 Three.js、角色和場景模型均取自本機檔案，由本機伺服器提供。

更新場景或程式後，從同一個 checkout 執行 `python3 tools/build-offline-landscape.py`，重新產生 `offline/landscape.html` 單檔。

## 全寺相遇驗收

- `app/?encounter=1` 直接進入山門近景。手機直幅確認老和尚全身和「棲心聖境」四字同時可見。
- 驗收頁的「十二相遇點」可依序切換站位。`app/?encounter=none` 固定不遇見，畫面應沒有老和尚或停留入口。
- 離線候選包同樣接受上述查詢參數。`?season=winter&encounter=1` 可同時驗收冬季預設下雪及山門站位。
- 在 Node.js 22.15 以上執行 `node --test tests/landscape-encounters.test.mjs`，校驗抽籤、相遇落腳、步道的七站雙向連通、台階落差、水面和障礙物淨空。

## 技術棧

- Three.js 0.160.0（本地化，離線可用）
- GLTFLoader 載入 GLB 模型
- OrbitControls（單指旋轉、雙指縮放）
