export const AUDITORY_TONES = ["do", "re", "mi", "fa", "sol", "la", "ti"] as const;

export type AuditoryTone = (typeof AUDITORY_TONES)[number];
export type Rng = () => number;

export interface AuditoryMemoryAudioAdapter {
  playTone(tone: AuditoryTone, durationMs: number): void;
  stop(): void;
}

const TONE_FREQUENCIES: Record<AuditoryTone, number> = {
  do: 261.63,
  re: 293.66,
  mi: 329.63,
  fa: 349.23,
  sol: 392,
  la: 440,
  ti: 493.88,
};

export function buildAuditorySequence(length: number, rng: Rng = Math.random): AuditoryTone[] {
  const noteCount = Math.max(1, Math.floor(length));
  return Array.from({ length: noteCount }, () => {
    const index = Math.min(AUDITORY_TONES.length - 1, Math.floor(rng() * AUDITORY_TONES.length));
    return AUDITORY_TONES[index]!;
  });
}

/** Web Audio implementation used in the browser; it stays inert when Web Audio is unavailable. */
export function createWebAudioToneAdapter(): AuditoryMemoryAudioAdapter {
  let context: AudioContext | null = null;
  const activeNodes = new Map<OscillatorNode, GainNode>();

  function audioContext(): AudioContext | null {
    if (context) return context;
    const scope = globalThis as typeof globalThis & {
      webkitAudioContext?: typeof AudioContext;
    };
    const AudioContextConstructor = scope.AudioContext ?? scope.webkitAudioContext;
    if (!AudioContextConstructor) return null;
    context = new AudioContextConstructor();
    return context;
  }

  function release(oscillator: OscillatorNode, gain: GainNode) {
    if (!activeNodes.has(oscillator)) return;
    activeNodes.delete(oscillator);
    oscillator.disconnect();
    gain.disconnect();
  }

  return {
    playTone(tone, durationMs) {
      const currentContext = audioContext();
      if (!currentContext) return;
      if (currentContext.state === "suspended") {
        void currentContext.resume().catch(() => undefined);
      }

      const oscillator = currentContext.createOscillator();
      const gain = currentContext.createGain();
      const startAt = currentContext.currentTime;
      const endAt = startAt + Math.max(50, durationMs) / 1000;

      oscillator.type = "sine";
      oscillator.frequency.setValueAtTime(TONE_FREQUENCIES[tone], startAt);
      gain.gain.setValueAtTime(0.0001, startAt);
      gain.gain.exponentialRampToValueAtTime(0.2, Math.min(endAt, startAt + 0.01));
      gain.gain.setValueAtTime(0.2, Math.max(startAt + 0.01, endAt - 0.03));
      gain.gain.exponentialRampToValueAtTime(0.0001, endAt);

      oscillator.connect(gain);
      gain.connect(currentContext.destination);
      activeNodes.set(oscillator, gain);
      oscillator.onended = () => release(oscillator, gain);
      oscillator.start(startAt);
      oscillator.stop(endAt);
    },

    stop() {
      for (const [oscillator, gain] of [...activeNodes]) {
        try {
          oscillator.stop();
        } catch {
          // The oscillator may already have reached its scheduled stop time.
        }
        release(oscillator, gain);
      }
      if (context && context.state !== "closed") {
        void context.close().catch(() => undefined);
      }
      context = null;
    },
  };
}
