import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";

export const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const shard = process.env.CI_NODE_INDEX;
export const reports = path.join(root, "reports", ...(shard ? ["ui", `shard-${shard}`] : []));
export const mockVideo = path.join(root, "reports/ui", ...(shard ? [`shard-${shard}`] : []), "mock.mp4");

export default function setup() {
  if (process.env.TRACKLENS_UI_URL) return;
  const video = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/video.json"), "utf8"));
  fs.mkdirSync(path.dirname(mockVideo), { recursive: true });
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
    "-f", "lavfi", "-i", `testsrc2=size=${video.size}:rate=${video.rate}`,
    "-t", String(video.duration_s), "-c:v", "libx264", "-pix_fmt", "yuv420p",
    "-movflags", "+faststart", mockVideo,
  ]);
}
