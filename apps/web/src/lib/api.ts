/**
 * API client — all backend calls go through these typed functions.
 * The Next.js rewrite forwards /api/* → http://localhost:8000/*.
 */

const BASE = "/api";

export interface VideoStatus {
  id: string;
  filename: string;
  duration: number | null;
  resolution: string | null;
  status: string;
  created_at: string;
}

export interface ScoreRecord {
  id: string;
  candidate_id: string;
  hook: number;
  context: number;
  payoff: number;
  standalone: number;
  value: number;
  virality: number;
  final_score: number;
  reason: string;
  missing_context: string[];
  critic_verdict: string | null;
  critic_reason: string | null;
  critic_confidence: number | null;
}

export interface Candidate {
  id: string;
  video_id: string;
  start_sec: number;
  end_sec: number;
  duration: number;
  text: string;
  status: string;
  score: ScoreRecord | null;
}

export interface CandidateList {
  video_id: string;
  total: number;
  candidates: Candidate[];
}

export interface JobResponse {
  job_id: string;
  status: string;
  message: string;
}

// ---------------------------------------------------------------------------
// Videos
// ---------------------------------------------------------------------------

export async function uploadVideo(file: File): Promise<{ id: string; filename: string; status: string }> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/videos`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getVideo(id: string): Promise<VideoStatus> {
  const res = await fetch(`${BASE}/videos/${id}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function processVideo(id: string): Promise<JobResponse> {
  const res = await fetch(`${BASE}/videos/${id}/process`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getCandidates(videoId: string): Promise<CandidateList> {
  const res = await fetch(`${BASE}/videos/${videoId}/candidates`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// ---------------------------------------------------------------------------
// Candidates
// ---------------------------------------------------------------------------

export async function approveCandidate(id: string, approved: boolean, notes?: string): Promise<JobResponse> {
  const res = await fetch(`${BASE}/candidates/${id}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved, notes }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function renderCandidate(id: string, caption_style = "default"): Promise<JobResponse> {
  const res = await fetch(`${BASE}/candidates/${id}/render`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caption_style }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// ---------------------------------------------------------------------------
// Clips
// ---------------------------------------------------------------------------

export async function getRender(renderId: string) {
  const res = await fetch(`${BASE}/clips/${renderId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export function downloadUrl(renderId: string): string {
  return `${BASE}/clips/${renderId}/download`;
}

// ---------------------------------------------------------------------------
// Evaluations
// ---------------------------------------------------------------------------

export async function submitEvaluation(payload: {
  candidate_id: string;
  human_label: "standalone" | "context_dependent" | "weak";
  notes?: string;
  reviewer?: string;
}) {
  const res = await fetch(`${BASE}/evaluations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getEvaluations(videoId?: string) {
  const url = videoId ? `${BASE}/evaluations?video_id=${videoId}` : `${BASE}/evaluations`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
