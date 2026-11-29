export function sampleLevel(frames: ArrayLike<number>, offset = 0, length = frames.length): number {
  const end = Math.min(frames.length, offset + length);
  let squares = 0;
  let count = 0;
  for (let i = offset; i < end; i += 8) {
    squares += frames[i] * frames[i];
    count++;
  }
  return count ? Math.min(1, Math.sqrt(squares / count) * 5) : 0;
}

// Decoding offline leaves the existing browser playback and autoplay behavior intact.
export async function loadReplyMeter(audio: HTMLAudioElement): Promise<() => number> {
  const context = new OfflineAudioContext(1, 1, 22050);
  const response = await fetch(audio.src);
  const decoded = await context.decodeAudioData(await response.arrayBuffer());
  const frames = decoded.getChannelData(0);
  return () => sampleLevel(frames, Math.floor(audio.currentTime * decoded.sampleRate), 1024);
}
