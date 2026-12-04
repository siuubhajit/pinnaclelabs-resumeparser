import type { CandidateListItem, CandidateResponse, MatchResponse } from "./types";

export const MOCK_CANDIDATE: CandidateResponse = {
  id: "cand-demo-001",
  file_hash: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  filename: "arjun_mehta_resume.pdf",
  file_type: "pdf",
  page_count: 1,
  ocr_used: false,
  verified: false,
  experience_years: 3.5,
  parsed: {
    name: "Arjun Mehta",
    email: "arjun.mehta@example.dev",
    phone: "+91 98201 55123",
    links: [
      "https://github.com/arjunmehta-dev",
      "https://linkedin.com/in/arjunmehta-swe",
    ],
    summary:
      "Backend and full-stack engineer with 3.5 years of experience building Python APIs, document pipelines, and React developer dashboards.",
    skills: [
      "Python",
      "FastAPI",
      "React",
      "TypeScript",
      "PostgreSQL",
      "SQLite",
      "Docker",
      "PyMuPDF",
      "Git",
    ],
    experience: [
      {
        company: "Northstar Systems",
        title: "Software Engineer",
        dates: "2023-01 - Present",
        bullets: [
          "Built FastAPI microservices processing 12,000+ daily PDFs with 99.4% uptime.",
          "Reduced document indexing latency by 42% using PyMuPDF block sorting and batch embeddings.",
          "Implemented React + TypeScript review dashboards used by 35 internal analysts.",
        ],
      },
      {
        company: "Kiteworks Analytics",
        title: "Junior Backend Developer",
        dates: "2021-07 - 2022-12",
        bullets: [
          "Designed SQLite and PostgreSQL schemas for candidate search and metadata filtering.",
          "Automated pytest and GitHub Actions CI pipelines cutting regression bugs by 30%.",
        ],
      },
    ],
    education: [
      {
        institution: "Pune Institute of Technology",
        degree: "B.Tech",
        field: "Computer Science",
        dates: "2017-08 - 2021-05",
        grade: "8.7 CGPA",
      },
    ],
    projects: [
      {
        name: "LocalDoc Extractor",
        description:
          "Offline document parser combining Tesseract OCR fallback with Pydantic schema validation.",
        tech: ["Python", "PyMuPDF", "OCR", "Pydantic"],
        link: "https://github.com/arjunmehta-dev/localdoc",
      },
    ],
    certifications: ["AWS Certified Cloud Practitioner"],
  },
  field_confidence: {
    name: "high",
    email: "high",
    phone: "high",
    links: "high",
    summary: "high",
    skills: "high",
    experience: "high",
    education: "high",
    projects: "medium",
    certifications: "high",
  },
  source_spans: {
    name: {
      page: 1,
      text: "Arjun Mehta",
      bbox: [48, 42, 220, 68],
      page_width: 612,
      page_height: 792,
    },
  },
  ats_report: {
    score: 92,
    checks: [
      {
        id: "contact_info",
        label: "Contact Info Present",
        passed: true,
        score: 15,
        max_score: 15,
        message: "Name, email, and phone number are clearly present.",
        suggestion: null,
      },
      {
        id: "standard_headings",
        label: "Standard Section Headings",
        passed: true,
        score: 15,
        max_score: 15,
        message: "Detected standard headings: experience, education, skills, projects.",
        suggestion: null,
      },
      {
        id: "action_verbs",
        label: "Action-Verb Bullets",
        passed: true,
        score: 15,
        max_score: 15,
        message: "5/5 bullets begin with strong action verbs.",
        suggestion: null,
      },
    ],
    heuristic_note:
      "Heuristic score weighted across formatting, structure, quantified impact, and parsing integrity; weights are project heuristics, not an external vendor score.",
  },
  raw_text:
    "Arjun Mehta\narjun.mehta@example.dev | +91 98201 55123\nhttps://github.com/arjunmehta-dev\n\nSummary\nBackend and full-stack engineer with 3.5 years of experience...",
  warnings: [],
  created_at: "2026-12-04T12:00:00Z",
  updated_at: "2026-12-04T12:00:00Z",
};

export const MOCK_CANDIDATE_LIST: CandidateListItem[] = [
  {
    id: MOCK_CANDIDATE.id,
    filename: MOCK_CANDIDATE.filename,
    file_type: MOCK_CANDIDATE.file_type,
    verified: MOCK_CANDIDATE.verified,
    ocr_used: MOCK_CANDIDATE.ocr_used,
    experience_years: MOCK_CANDIDATE.experience_years,
    ats_score: MOCK_CANDIDATE.ats_report.score,
    name: MOCK_CANDIDATE.parsed.name,
    email: MOCK_CANDIDATE.parsed.email,
    skills: MOCK_CANDIDATE.parsed.skills,
    latest_title: MOCK_CANDIDATE.parsed.experience[0]?.title ?? null,
    created_at: MOCK_CANDIDATE.created_at,
    updated_at: MOCK_CANDIDATE.updated_at,
  },
];

export const MOCK_MATCH_RESPONSE: MatchResponse = {
  jd_role: "Senior Python Backend Engineer",
  jd_required_skills: ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes"],
  jd_min_years: 3,
  results: [
    {
      candidate_id: MOCK_CANDIDATE.id,
      candidate_name: "Arjun Mehta",
      overall_score: 84.6,
      skill_score: 80.0,
      semantic_score: 82.0,
      experience_score: 100.0,
      matched_skills: ["Python", "FastAPI", "PostgreSQL", "Docker"],
      missing_skills: ["Kubernetes"],
      suggestions: [
        "Address missing JD skills (Kubernetes) by adding genuine projects or relevant experience bullets.",
        "Experience duration meets or exceeds the target requirement.",
      ],
      ats_with_jd: null,
    },
  ],
};
