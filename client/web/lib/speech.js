// Read the report aloud with the browser's built-in text-to-speech (no server, no cost).
import { localizeAnalysis } from "./i18n";

export function speechSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

// True when the device has a voice for this language. Voices can load late, so an empty list means "unknown".
export function hasVoice(langTag) {
  if (!speechSupported()) return false;
  const voices = window.speechSynthesis.getVoices();
  if (voices.length === 0) return true;
  const base = langTag.split("-")[0].toLowerCase();
  return voices.some((v) => v.lang.toLowerCase().startsWith(base));
}

// helpers = { t, crop, soil } from useLang(). Short sentences: some browsers cut off one long utterance after ~15 s.
export function buildSpokenReport(rawAnalysis, prediction, cropChoice, { t, crop, soil }) {
  const analysis = localizeAnalysis(rawAnalysis, t);
  const unitWords = (u) => (u === "kg/ha" ? t("unit.kgha") : u === "%" ? t("unit.percent") : u || "");
  const lines = [];
  lines.push(t("speak.score", { score: analysis.health_score, label: analysis.health_label }));
  for (const r of analysis.ratings) {
    const unit = unitWords(r.unit);
    lines.push(`${r.label}: ${r.value}${unit ? " " + unit : ""}. ${r.level_label}.`);
  }
  lines.push(t("analysis.whatToDo"));
  analysis.actions.forEach((a) => lines.push(a));

  if (prediction?.available) {
    const top = prediction.soil?.top?.[0];
    if (top && prediction.soil.recognised) lines.push(t("speak.soil", { soil: soil(top.soil) }));
    if (prediction.crops?.available && prediction.crops.top.length) {
      lines.push(t("speak.crops", { list: prediction.crops.top.map((c) => crop(c.crop)).join(", ") }));
    }
    if (cropChoice && prediction.fertilizer?.available && prediction.fertilizer.top.length) {
      lines.push(t("speak.fert", { crop: crop(cropChoice), list: prediction.fertilizer.top.map((f) => f.fertilizer).join(", ") }));
    }
  }
  lines.push(t("speak.close"));
  return lines;
}

export function speakLines(lines, { langTag = "en-IN", onEnd } = {}) {
  if (!speechSupported()) return false;
  const synth = window.speechSynthesis;
  synth.cancel();
  lines.forEach((text, i) => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = langTag;
    u.rate = 0.95;
    if (i === lines.length - 1) {
      u.onend = () => onEnd?.();
      u.onerror = () => onEnd?.();
    }
    synth.speak(u);
  });
  return true;
}

export function stopSpeaking() {
  if (speechSupported()) window.speechSynthesis.cancel();
}
