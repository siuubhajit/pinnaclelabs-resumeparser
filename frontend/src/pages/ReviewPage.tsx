import { useEffect, useState } from "react";
import AddIcon from "@mui/icons-material/Add";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import DownloadIcon from "@mui/icons-material/Download";
import HubIcon from "@mui/icons-material/Hub";
import {
  Box,
  Button,
  Chip,
  Grid2 as Grid,
  IconButton,
  Menu,
  MenuItem,
  Paper,
  Skeleton,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { apiClient } from "../api/client";
import type { CandidateResponse, ResumeData } from "../api/types";
import { AtsReportPanel } from "../components/AtsReportPanel";
import { ConfidenceDot } from "../components/ConfidenceDot";
import { DocumentPreview } from "../components/DocumentPreview";
import { JsonViewer } from "../components/JsonViewer";

interface ReviewPageProps {
  candidate: CandidateResponse | null;
  loading: boolean;
  onSave: (id: string, parsed: ResumeData) => Promise<void>;
  onSendToMatch: (id: string) => void;
  onBackToUpload: () => void;
}

function FieldLabel({
  label,
  confidence,
}: {
  label: string;
  confidence?: "high" | "medium" | "low";
}) {
  return (
    <Stack direction="row" spacing={0.75} alignItems="center" sx={{ mb: 0.5 }}>
      <ConfidenceDot level={confidence} label={label} />
      <Typography variant="caption" color="text.secondary" fontWeight={600}>
        {label}
      </Typography>
    </Stack>
  );
}

export function ReviewPage({
  candidate,
  loading,
  onSave,
  onSendToMatch,
  onBackToUpload,
}: ReviewPageProps) {
  const theme = useTheme();
  const g = theme.gruvbox;
  const isSmall = useMediaQuery(theme.breakpoints.down("lg"));

  const [draft, setDraft] = useState<ResumeData | null>(null);
  const [saving, setSaving] = useState(false);
  const [newSkill, setNewSkill] = useState("");
  const [newLink, setNewLink] = useState("");
  const [newCert, setNewCert] = useState("");
  const [rightTab, setRightTab] = useState<"json" | "ats">("ats");
  const [mobilePane, setMobilePane] = useState<"preview" | "form" | "insights">("form");
  const [activeField, setActiveField] = useState<string | null>(null);
  const [activeSearchText, setActiveSearchText] = useState<string | null>(null);
  const [exportAnchor, setExportAnchor] = useState<HTMLElement | null>(null);

  useEffect(() => {
    if (candidate) {
      setDraft(structuredClone(candidate.parsed));
      setActiveField(null);
      setActiveSearchText(null);
    } else {
      setDraft(null);
    }
  }, [candidate]);

  if (loading) {
    return (
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Skeleton variant="rounded" height={580} />
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Skeleton variant="rounded" height={580} />
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Skeleton variant="rounded" height={580} />
        </Grid>
      </Grid>
    );
  }

  if (!candidate || !draft) {
    return (
      <Paper sx={{ p: 5, textAlign: "center" }}>
        <Typography variant="h6">No resume selected for review</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 1, mb: 2.5 }}>
          Upload a PDF or DOCX resume, or pick an existing candidate from the Candidates table.
        </Typography>
        <Button variant="contained" onClick={onBackToUpload}>
          Go to Upload
        </Button>
      </Paper>
    );
  }

  const focusField = (fieldKey: string, searchText: string | null | undefined) => {
    setActiveField(fieldKey);
    setActiveSearchText(searchText ?? null);
  };

  const handleSaveClick = async () => {
    setSaving(true);
    try {
      await onSave(candidate.id, draft);
    } finally {
      setSaving(false);
    }
  };

  const previewPane = (
    <DocumentPreview
      fileUrl={apiClient.getCandidateFileUrl(candidate.id)}
      fileType={candidate.file_type}
      filename={candidate.filename}
      rawText={candidate.raw_text}
      activeField={activeField}
      activeSpan={activeField ? candidate.source_spans[activeField] ?? null : null}
      activeSearchText={activeSearchText}
      ocrUsed={candidate.ocr_used}
    />
  );

  const formPane = (
    <Stack spacing={2} sx={{ maxHeight: { lg: "75vh" }, overflowY: { lg: "auto" }, pr: { lg: 0.5 } }}>
      {/* Basics */}
      <Paper sx={{ p: 2.25 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
          <Typography variant="subtitle1">Basics</Typography>
          {candidate.verified && (
            <Chip
              size="small"
              icon={<CheckCircleIcon />}
              label="Verified"
              sx={{ backgroundColor: g.surfaceContainerHigh, color: g.success }}
            />
          )}
        </Stack>

        <Stack spacing={1.75}>
          <Box>
            <FieldLabel label="Full Name" confidence={candidate.field_confidence.name} />
            <TextField
              fullWidth
              value={draft.name ?? ""}
              onFocus={() => focusField("name", draft.name)}
              onChange={(e) => setDraft({ ...draft, name: e.target.value || null })}
            />
          </Box>

          <Grid container spacing={1.5}>
            <Grid size={{ xs: 12, sm: 6 }}>
              <FieldLabel label="Email" confidence={candidate.field_confidence.email} />
              <TextField
                fullWidth
                value={draft.email ?? ""}
                onFocus={() => focusField("email", draft.email)}
                onChange={(e) => setDraft({ ...draft, email: e.target.value || null })}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6 }}>
              <FieldLabel label="Phone" confidence={candidate.field_confidence.phone} />
              <TextField
                fullWidth
                value={draft.phone ?? ""}
                onFocus={() => focusField("phone", draft.phone)}
                onChange={(e) => setDraft({ ...draft, phone: e.target.value || null })}
              />
            </Grid>
          </Grid>

          <Box>
            <FieldLabel label="Links" confidence={candidate.field_confidence.links} />
            <Stack direction="row" flexWrap="wrap" gap={0.75} sx={{ mb: 1 }}>
              {draft.links.map((link, idx) => (
                <Chip
                  key={`${link}-${idx}`}
                  label={link}
                  onClick={() => focusField("links", link.replace(/^https?:\/\//, ""))}
                  onDelete={() =>
                    setDraft({ ...draft, links: draft.links.filter((_, i) => i !== idx) })
                  }
                />
              ))}
            </Stack>
            <Stack direction="row" spacing={1}>
              <TextField
                fullWidth
                placeholder="Add GitHub, LinkedIn, or portfolio URL"
                value={newLink}
                onChange={(e) => setNewLink(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && newLink.trim()) {
                    e.preventDefault();
                    setDraft({ ...draft, links: [...draft.links, newLink.trim()] });
                    setNewLink("");
                  }
                }}
              />
              <Button
                variant="outlined"
                onClick={() => {
                  if (newLink.trim()) {
                    setDraft({ ...draft, links: [...draft.links, newLink.trim()] });
                    setNewLink("");
                  }
                }}
              >
                Add
              </Button>
            </Stack>
          </Box>

          <Box>
            <FieldLabel label="Summary" confidence={candidate.field_confidence.summary} />
            <TextField
              fullWidth
              multiline
              minRows={3}
              value={draft.summary ?? ""}
              onFocus={() => focusField("summary", draft.summary?.slice(0, 48))}
              onChange={(e) => setDraft({ ...draft, summary: e.target.value || null })}
            />
          </Box>
        </Stack>
      </Paper>

      {/* Skills */}
      <Paper sx={{ p: 2.25 }}>
        <FieldLabel label={`Skills (${draft.skills.length})`} confidence={candidate.field_confidence.skills} />
        <Stack direction="row" flexWrap="wrap" gap={0.75} sx={{ my: 1 }}>
          {draft.skills.map((skill, idx) => (
            <Chip
              key={`${skill}-${idx}`}
              label={skill}
              onClick={() => focusField("skills", skill)}
              onDelete={() =>
                setDraft({ ...draft, skills: draft.skills.filter((_, i) => i !== idx) })
              }
              sx={{ backgroundColor: g.surfaceContainerHigh }}
            />
          ))}
        </Stack>
        <Stack direction="row" spacing={1}>
          <TextField
            fullWidth
            placeholder="Add skill (e.g. FastAPI, React)"
            value={newSkill}
            onChange={(e) => setNewSkill(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && newSkill.trim()) {
                e.preventDefault();
                setDraft({ ...draft, skills: [...draft.skills, newSkill.trim()] });
                setNewSkill("");
              }
            }}
          />
          <Button
            variant="outlined"
            startIcon={<AddIcon />}
            onClick={() => {
              if (newSkill.trim()) {
                setDraft({ ...draft, skills: [...draft.skills, newSkill.trim()] });
                setNewSkill("");
              }
            }}
          >
            Add
          </Button>
        </Stack>
      </Paper>

      {/* Experience */}
      <Paper sx={{ p: 2.25 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
          <FieldLabel
            label={`Experience (${candidate.experience_years} yrs)`}
            confidence={candidate.field_confidence.experience}
          />
          <Button
            size="small"
            startIcon={<AddIcon />}
            onClick={() =>
              setDraft({
                ...draft,
                experience: [
                  ...draft.experience,
                  { company: "", title: "", dates: "", bullets: [] },
                ],
              })
            }
          >
            Add Role
          </Button>
        </Stack>

        <Stack spacing={1.5}>
          {draft.experience.map((exp, idx) => (
            <Paper
              key={idx}
              sx={{
                p: 1.75,
                backgroundColor: g.surfaceContainer,
                borderLeft: `3px solid ${g.primary}`,
              }}
            >
              <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
                <Stack direction="row" spacing={0.75} alignItems="center">
                  <ConfidenceDot
                    level={candidate.field_confidence[`experience.${idx}.company`]}
                    label={`Role ${idx + 1}`}
                  />
                  <Typography variant="subtitle2">Role #{idx + 1}</Typography>
                </Stack>
                <IconButton
                  size="small"
                  aria-label="Remove role"
                  onClick={() =>
                    setDraft({
                      ...draft,
                      experience: draft.experience.filter((_, i) => i !== idx),
                    })
                  }
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Stack>

              <Grid container spacing={1.25}>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label="Title"
                    value={exp.title}
                    onFocus={() => focusField(`experience.${idx}`, exp.title)}
                    onChange={(e) => {
                      const next = [...draft.experience];
                      next[idx] = { ...exp, title: e.target.value };
                      setDraft({ ...draft, experience: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label="Company"
                    value={exp.company}
                    onFocus={() => focusField(`experience.${idx}.company`, exp.company)}
                    onChange={(e) => {
                      const next = [...draft.experience];
                      next[idx] = { ...exp, company: e.target.value };
                      setDraft({ ...draft, experience: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12 }}>
                  <TextField
                    fullWidth
                    label="Dates"
                    value={exp.dates}
                    onFocus={() => focusField(`experience.${idx}`, exp.dates)}
                    onChange={(e) => {
                      const next = [...draft.experience];
                      next[idx] = { ...exp, dates: e.target.value };
                      setDraft({ ...draft, experience: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12 }}>
                  <TextField
                    fullWidth
                    multiline
                    minRows={3}
                    label="Bullets (one per line)"
                    value={exp.bullets.join("\n")}
                    onFocus={() => focusField(`experience.${idx}`, exp.bullets[0]?.slice(0, 40))}
                    onChange={(e) => {
                      const next = [...draft.experience];
                      next[idx] = {
                        ...exp,
                        bullets: e.target.value.split("\n"),
                      };
                      setDraft({ ...draft, experience: next });
                    }}
                  />
                </Grid>
              </Grid>
            </Paper>
          ))}
        </Stack>
      </Paper>

      {/* Education */}
      <Paper sx={{ p: 2.25 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
          <FieldLabel label="Education" confidence={candidate.field_confidence.education} />
          <Button
            size="small"
            startIcon={<AddIcon />}
            onClick={() =>
              setDraft({
                ...draft,
                education: [
                  ...draft.education,
                  { institution: "", degree: "", field: null, dates: null, grade: null },
                ],
              })
            }
          >
            Add Education
          </Button>
        </Stack>
        <Stack spacing={1.5}>
          {draft.education.map((edu, idx) => (
            <Paper key={idx} sx={{ p: 1.5, backgroundColor: g.surfaceContainer }}>
              <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
                <Typography variant="subtitle2">Degree #{idx + 1}</Typography>
                <IconButton
                  size="small"
                  aria-label="Remove education"
                  onClick={() =>
                    setDraft({
                      ...draft,
                      education: draft.education.filter((_, i) => i !== idx),
                    })
                  }
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Stack>
              <Grid container spacing={1.25}>
                <Grid size={{ xs: 12 }}>
                  <TextField
                    fullWidth
                    label="Institution"
                    value={edu.institution}
                    onFocus={() => focusField(`education.${idx}`, edu.institution)}
                    onChange={(e) => {
                      const next = [...draft.education];
                      next[idx] = { ...edu, institution: e.target.value };
                      setDraft({ ...draft, education: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label="Degree"
                    value={edu.degree}
                    onFocus={() => focusField(`education.${idx}`, edu.degree)}
                    onChange={(e) => {
                      const next = [...draft.education];
                      next[idx] = { ...edu, degree: e.target.value };
                      setDraft({ ...draft, education: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <TextField
                    fullWidth
                    label="Field of Study"
                    value={edu.field ?? ""}
                    onChange={(e) => {
                      const next = [...draft.education];
                      next[idx] = { ...edu, field: e.target.value || null };
                      setDraft({ ...draft, education: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 6 }}>
                  <TextField
                    fullWidth
                    label="Dates"
                    value={edu.dates ?? ""}
                    onChange={(e) => {
                      const next = [...draft.education];
                      next[idx] = { ...edu, dates: e.target.value || null };
                      setDraft({ ...draft, education: next });
                    }}
                  />
                </Grid>
                <Grid size={{ xs: 6 }}>
                  <TextField
                    fullWidth
                    label="Grade / GPA"
                    value={edu.grade ?? ""}
                    onChange={(e) => {
                      const next = [...draft.education];
                      next[idx] = { ...edu, grade: e.target.value || null };
                      setDraft({ ...draft, education: next });
                    }}
                  />
                </Grid>
              </Grid>
            </Paper>
          ))}
        </Stack>
      </Paper>

      {/* Projects & Certifications */}
      <Paper sx={{ p: 2.25 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
          <FieldLabel label="Projects" confidence={candidate.field_confidence.projects} />
          <Button
            size="small"
            startIcon={<AddIcon />}
            onClick={() =>
              setDraft({
                ...draft,
                projects: [
                  ...draft.projects,
                  { name: "", description: null, tech: [], link: null },
                ],
              })
            }
          >
            Add Project
          </Button>
        </Stack>
        <Stack spacing={1.5} sx={{ mb: 2.5 }}>
          {draft.projects.map((proj, idx) => (
            <Paper key={idx} sx={{ p: 1.5, backgroundColor: g.surfaceContainer }}>
              <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
                <Typography variant="subtitle2">Project #{idx + 1}</Typography>
                <IconButton
                  size="small"
                  onClick={() =>
                    setDraft({
                      ...draft,
                      projects: draft.projects.filter((_, i) => i !== idx),
                    })
                  }
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Stack>
              <Stack spacing={1.25}>
                <TextField
                  fullWidth
                  label="Project Name"
                  value={proj.name}
                  onFocus={() => focusField(`projects.${idx}`, proj.name)}
                  onChange={(e) => {
                    const next = [...draft.projects];
                    next[idx] = { ...proj, name: e.target.value };
                    setDraft({ ...draft, projects: next });
                  }}
                />
                <TextField
                  fullWidth
                  multiline
                  minRows={2}
                  label="Description"
                  value={proj.description ?? ""}
                  onChange={(e) => {
                    const next = [...draft.projects];
                    next[idx] = { ...proj, description: e.target.value || null };
                    setDraft({ ...draft, projects: next });
                  }}
                />
                <TextField
                  fullWidth
                  label="Tech Stack (comma separated)"
                  value={proj.tech.join(", ")}
                  onChange={(e) => {
                    const next = [...draft.projects];
                    next[idx] = {
                      ...proj,
                      tech: e.target.value
                        .split(",")
                        .map((s) => s.trim())
                        .filter(Boolean),
                    };
                    setDraft({ ...draft, projects: next });
                  }}
                />
              </Stack>
            </Paper>
          ))}
        </Stack>

        <FieldLabel
          label="Certifications"
          confidence={candidate.field_confidence.certifications}
        />
        <Stack direction="row" flexWrap="wrap" gap={0.75} sx={{ my: 1 }}>
          {draft.certifications.map((cert, idx) => (
            <Chip
              key={`${cert}-${idx}`}
              label={cert}
              onClick={() => focusField("certifications", cert)}
              onDelete={() =>
                setDraft({
                  ...draft,
                  certifications: draft.certifications.filter((_, i) => i !== idx),
                })
              }
            />
          ))}
        </Stack>
        <Stack direction="row" spacing={1}>
          <TextField
            fullWidth
            placeholder="Add certification"
            value={newCert}
            onChange={(e) => setNewCert(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && newCert.trim()) {
                e.preventDefault();
                setDraft({
                  ...draft,
                  certifications: [...draft.certifications, newCert.trim()],
                });
                setNewCert("");
              }
            }}
          />
          <Button
            variant="outlined"
            onClick={() => {
              if (newCert.trim()) {
                setDraft({
                  ...draft,
                  certifications: [...draft.certifications, newCert.trim()],
                });
                setNewCert("");
              }
            }}
          >
            Add
          </Button>
        </Stack>
      </Paper>
    </Stack>
  );

  const insightsPane = (
    <Paper sx={{ p: 2, height: "100%", display: "flex", flexDirection: "column" }}>
      <Tabs
        value={rightTab}
        onChange={(_e, val) => setRightTab(val)}
        sx={{ mb: 2, borderBottom: `1px solid ${g.surfaceContainerHigh}` }}
      >
        <Tab value="ats" label={`ATS Report (${candidate.ats_report.score})`} />
        <Tab value="json" label="JSON" />
      </Tabs>
      <Box sx={{ flex: 1, overflowY: "auto", maxHeight: "68vh" }}>
        {rightTab === "ats" ? (
          <AtsReportPanel report={candidate.ats_report} />
        ) : (
          <JsonViewer data={draft} />
        )}
      </Box>
    </Paper>
  );

  return (
    <Stack spacing={2}>
      {isSmall && (
        <Tabs
          value={mobilePane}
          onChange={(_e, val) => setMobilePane(val)}
          variant="fullWidth"
          sx={{
            backgroundColor: g.surface,
            borderRadius: 4,
            border: `1px solid ${g.surfaceContainerHigh}`,
          }}
        >
          <Tab value="preview" label="Document" />
          <Tab value="form" label="Fields" />
          <Tab value="insights" label="ATS & JSON" />
        </Tabs>
      )}

      {isSmall ? (
        <Box>
          {mobilePane === "preview" && previewPane}
          {mobilePane === "form" && formPane}
          {mobilePane === "insights" && insightsPane}
        </Box>
      ) : (
        <Grid container spacing={2}>
          <Grid size={{ lg: 4 }}>{previewPane}</Grid>
          <Grid size={{ lg: 4 }}>{formPane}</Grid>
          <Grid size={{ lg: 4 }}>{insightsPane}</Grid>
        </Grid>
      )}

      {/* Sticky Bottom Action Bar */}
      <Paper
        sx={{
          p: 1.75,
          px: 2.5,
          backgroundColor: g.surfaceContainer,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 1.5,
          position: "sticky",
          bottom: 12,
        }}
      >
        <Stack direction="row" spacing={1} alignItems="center">
          <Typography variant="body2" color="text.secondary">
            {draft.name || candidate.filename}
          </Typography>
          <Chip
            size="small"
            label={`${candidate.experience_years} yrs exp`}
            sx={{ backgroundColor: g.surfaceContainerHigh }}
          />
        </Stack>

        <Stack direction="row" spacing={1.25} flexWrap="wrap">
          <Button
            variant="outlined"
            startIcon={<HubIcon />}
            onClick={() => onSendToMatch(candidate.id)}
          >
            Match to JD
          </Button>
          <Button
            variant="outlined"
            startIcon={<DownloadIcon />}
            onClick={(e) => setExportAnchor(e.currentTarget)}
          >
            Export
          </Button>
          <Menu
            anchorEl={exportAnchor}
            open={Boolean(exportAnchor)}
            onClose={() => setExportAnchor(null)}
          >
            <MenuItem
              component="a"
              href={apiClient.getCandidateExportUrl(candidate.id, "json")}
              onClick={() => setExportAnchor(null)}
            >
              Export JSON
            </MenuItem>
            <MenuItem
              component="a"
              href={apiClient.getCandidateExportUrl(candidate.id, "csv")}
              onClick={() => setExportAnchor(null)}
            >
              Export CSV
            </MenuItem>
          </Menu>

          <Button
            variant="contained"
            startIcon={<CheckCircleIcon />}
            disabled={saving}
            onClick={() => void handleSaveClick()}
          >
            {saving ? "Saving..." : "Verify and save"}
          </Button>
        </Stack>
      </Paper>
    </Stack>
  );
}
