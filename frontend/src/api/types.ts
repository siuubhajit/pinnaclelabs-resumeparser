export type ConfidenceLevel = "high" | "medium" | "low";
export type JobStage =
  | "queued"
  | "extract"
  | "ocr_check"
  | "structure"
  | "validate"
  | "done"
  | "failed";
export type JobStatus = "pending" | "running" | "done" | "failed";

export interface ExperienceItem {
  company: string;
  title: string;
  dates: string;
  bullets: string[];
}

export interface EducationItem {
  institution: string;
  degree: string;
  field: string | null;
  dates: string | null;
  grade: string | null;
}

export interface ProjectItem {
  name: string;
  description: string | null;
  tech: string[];
  link: string | null;
}

export interface ResumeData {
  name: string | null;
  email: string | null;
  phone: string | null;
  links: string[];
  summary: string | null;
  skills: string[];
  experience: ExperienceItem[];
  education: EducationItem[];
  projects: ProjectItem[];
  certifications: string[];
}

export interface SourceSpan {
  page: number;
  text: string;
  bbox: number[] | null;
  page_width: number | null;
  page_height: number | null;
}

export interface ATSCheckItem {
  id: string;
  label: string;
  passed: boolean;
  score: number;
  max_score: number;
  message: string;
  suggestion: string | null;
}

export interface ATSReport {
  score: number;
  checks: ATSCheckItem[];
  heuristic_note: string;
}

export interface CandidateResponse {
  id: string;
  file_hash: string;
  filename: string;
  file_type: "pdf" | "docx";
  page_count: number;
  ocr_used: boolean;
  verified: boolean;
  experience_years: number;
  parsed: ResumeData;
  field_confidence: Record<string, ConfidenceLevel>;
  source_spans: Record<string, SourceSpan>;
  ats_report: ATSReport;
  raw_text: string;
  warnings: string[];
  created_at: string;
  updated_at: string;
}

export interface CandidateListItem {
  id: string;
  filename: string;
  file_type: "pdf" | "docx";
  verified: boolean;
  ocr_used: boolean;
  experience_years: number;
  ats_score: number;
  name: string | null;
  email: string | null;
  skills: string[];
  latest_title: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobStatusResponse {
  job_id: string;
  filename: string;
  status: JobStatus;
  stage: JobStage;
  progress: number;
  message: string;
  warnings: string[];
  cached: boolean;
  candidate_id: string | null;
  result: CandidateResponse | null;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface HealthResponse {
  status: "ok" | "degraded" | "down";
  lm_studio_reachable: boolean;
  lm_studio_url: string;
  chat_model: string;
  chat_model_loaded: boolean;
  embed_model: string;
  embed_model_loaded: boolean;
  loaded_models: string[];
  error: string | null;
}

export interface CandidateMatchResult {
  candidate_id: string;
  candidate_name: string | null;
  overall_score: number;
  skill_score: number;
  semantic_score: number;
  experience_score: number;
  matched_skills: string[];
  missing_skills: string[];
  suggestions: string[];
  ats_with_jd: ATSReport | null;
}

export interface MatchResponse {
  jd_role: string | null;
  jd_required_skills: string[];
  jd_min_years: number | null;
  results: CandidateMatchResult[];
}

export interface SettingsPayload {
  lm_studio_url: string;
  lm_studio_model: string;
  lm_studio_embed_model: string;
  lm_studio_mode: "json_schema" | "json";
}

export interface SampleInfo {
  name: string;
  filename: string;
  description: string;
  file_type: "pdf" | "docx";
}
