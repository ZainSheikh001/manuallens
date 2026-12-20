"use client";

import { FormEvent, useEffect, useState } from "react";
import styles from "./page.module.css";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Manual = { manual_id: string; brand: string; model: string; title: string };
type Citation = { manual_id: string; page_number: number; image_url: string };
type Result = {
  status: "answered" | "refused";
  answer: string;
  refusal_reason: string | null;
  citations: Citation[];
  retrieved: { manual_id: string; page_number: number; score: number }[];
  photo_description: string | null;
  timings_ms: Record<string, number>;
  safety_notice: string;
};

export default function Ask() {
  const [manuals, setManuals] = useState<Manual[]>([]);
  const [question, setQuestion] = useState("");
  const [manualId, setManualId] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [shown, setShown] = useState<Citation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch(`${API}/manuals`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setManuals)
      .catch(() => setError("Cannot reach the ManualLens API."));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    setShown(null);
    try {
      let res: Response;
      if (photo) {
        if (photo.size > 5 * 1024 * 1024) throw new Error("Photos must be 5 MB or smaller.");
        const form = new FormData();
        form.append("photo", photo);
        form.append("question", question);
        if (manualId) form.append("manual_id", manualId);
        res = await fetch(`${API}/query/photo`, { method: "POST", body: form });
      } else {
        res = await fetch(`${API}/query`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, manual_id: manualId || null }),
        });
      }
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
      }
      const data: Result = await res.json();
      setResult(data);
      setShown(data.citations[0] ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form className={styles.form} onSubmit={submit}>
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. My Daikin FTXS shows error E7. What does it mean?"
          rows={3}
          maxLength={500}
          required={!photo}
        />
        <div className={styles.row}>
          <select value={manualId} onChange={(e) => setManualId(e.target.value)}>
            <option value="">All manuals</option>
            {manuals.map((m) => (
              <option key={m.manual_id} value={m.manual_id}>
                {m.brand} {m.model}
              </option>
            ))}
          </select>
          <label className={styles.file}>
            {photo ? photo.name : "Add a photo (optional)"}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
            />
          </label>
          <button type="submit" disabled={busy}>
            {busy ? "Searching…" : "Ask"}
          </button>
        </div>
      </form>

      {error && <p className={styles.error}>{error}</p>}

      {result && (
        <section className={styles.result}>
          <div className={styles.answer}>
            {result.photo_description && (
              <p className={styles.meta}>Photo read as: {result.photo_description}</p>
            )}
            {result.status === "answered" ? (
              <p>{result.answer}</p>
            ) : (
              <p className={styles.refusal}>
                {result.answer}
                <br />
                <small>Reason: {result.refusal_reason}</small>
              </p>
            )}
            {result.citations.length > 0 && (
              <ul className={styles.cites}>
                {result.citations.map((c) => (
                  <li key={`${c.manual_id}-${c.page_number}`}>
                    <button type="button" onClick={() => setShown(c)}>
                      {c.manual_id}, page {c.page_number}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <p className={styles.notice} role="note">
              ⚠ {result.safety_notice}
            </p>
            <p className={styles.meta}>
              {Object.entries(result.timings_ms)
                .map(([k, v]) => `${k} ${Math.round(v)} ms`)
                .join(" · ")}
            </p>
          </div>
          {shown && (
            <figure className={styles.page}>
              {/* eslint-disable-next-line @next/next/no-img-element -- served by the API, not Next */}
              <img
                src={`${API}${shown.image_url}`}
                alt={`${shown.manual_id} page ${shown.page_number}`}
              />
              <figcaption>
                {shown.manual_id}, PDF page {shown.page_number}
              </figcaption>
            </figure>
          )}
        </section>
      )}
    </>
  );
}
