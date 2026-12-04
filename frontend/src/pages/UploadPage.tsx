import { ChangeEvent, DragEvent, useEffect, useRef, useState } from "react";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import DescriptionIcon from "@mui/icons-material/Description";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  LinearProgress,
  List,
  ListItemButton,
  ListItemText,
  Paper,
  Stack,
  Step,
  StepLabel,
  Stepper,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import type { CandidateResponse, JobStage, JobStatusResponse, SampleInfo } from "../api/types";

interface UploadPageProps {
  onOpenCandidate: (candidateId: string, initialData?: CandidateResponse | null) => void;
  onNotify: (message: string, severity?: "info" | "success" | "warning" | "error") => void;
}

const STEPS: Array<{ key: JobStage; label: string }> = [
  { key: "extract", label: "Extract" },
  { key: "ocr_check", label: "OCR check" },
  { key: "structure", label: "Structure" },
  { key: "validate", label: "Validate" },
];

function activeStepIndex(stage: JobStage): number {
  if (stage === "done") return 4;
  const idx = STEPS.findIndex((s) => s.key === stage);
  return idx >= 0 ? idx : 0;
}

export function UploadPage({ onOpenCandidate, onNotify }: UploadPageProps) {
  const theme = useTheme();
  const g = theme.gruvbox;
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [jobs, setJobs] = useState<JobStatusResponse[]>([]);
  const [sampleModalOpen, setSampleModalOpen] = useState(false);
  const warnedJobsRef = useRef<Set<string>>(new Set());

  const { data: samples = [] } = useQuery<SampleInfo[]>({
    queryKey: ["samples"],
    queryFn: apiClient.listSamples,
    retry: false,
  });

  // Poll pending/running jobs every 900ms
  useEffect(() => {
    const activeJobs = jobs.filter((j) => j.status === "pending" || j.status === "running");
    if (activeJobs.length === 0) return;

    const timer = window.setInterval(async () => {
      const updates = await Promise.all(
        activeJobs.map(async (job) => {
          try {
            return await apiClient.getJob(job.job_id);
          } catch {
            return job;
          }
        }),
      );

      setJobs((prev) =>
        prev.map((oldJob) => updates.find((u) => u.job_id === oldJob.job_id) ?? oldJob),
      );

      for (const updated of updates) {
        if (updated.warnings.length > 0 && !warnedJobsRef.current.has(updated.job_id)) {
          warnedJobsRef.current.add(updated.job_id);
          onNotify(updated.warnings[0], "warning");
        }
        if (updated.status === "done" && !warnedJobsRef.current.has(`${updated.job_id}-done`)) {
          warnedJobsRef.current.add(`${updated.job_id}-done`);
          onNotify(
            updated.cached
              ? `${updated.filename}: returned saved parse (matching SHA-256).`
              : `${updated.filename}: parsed successfully.`,
            "success",
          );
        } else if (
          updated.status === "failed" &&
          !warnedJobsRef.current.has(`${updated.job_id}-fail`)
        ) {
          warnedJobsRef.current.add(`${updated.job_id}-fail`);
          onNotify(updated.error || `Failed to parse ${updated.filename}`, "error");
        }
      }
    }, 900);

    return () => window.clearInterval(timer);
  }, [jobs, onNotify]);

  const handleFiles = async (fileList: FileList | File[]) => {
    const files = Array.from(fileList);
    for (const file of files) {
      const lower = file.name.toLowerCase();
      if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
        onNotify(`Skipped ${file.name}: only PDF and DOCX resumes are supported.`, "warning");
        continue;
      }
      try {
        const job = await apiClient.uploadResume(file);
        setJobs((prev) => [job, ...prev]);
        if (job.cached) {
          onNotify(`${file.name}: matched existing SHA-256 record.`, "info");
        }
      } catch (err) {
        onNotify(err instanceof Error ? err.message : `Upload failed for ${file.name}`, "error");
      }
    }
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files?.length) {
      void handleFiles(e.dataTransfer.files);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.length) {
      void handleFiles(e.target.files);
      e.target.value = "";
    }
  };

  const handleParseSample = async (sampleName: string) => {
    setSampleModalOpen(false);
    try {
      const job = await apiClient.parseSample(sampleName);
      setJobs((prev) => [job, ...prev]);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Could not start sample parsing.",
        "error",
      );
    }
  };

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4">Upload Resumes</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
          Everything stays on your machine — PDF and DOCX parsing runs through local extraction,
          Tesseract OCR fallback, and LM Studio.
        </Typography>
      </Box>

      <Paper
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        sx={{
          p: { xs: 4, md: 6 },
          textAlign: "center",
          borderRadius: "28px",
          border: `2px dashed ${dragging ? g.primary : g.outline}`,
          backgroundColor: dragging ? g.surfaceContainer : g.surface,
          transition: "border-color 200ms ease, background-color 200ms ease",
          cursor: "pointer",
        }}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx"
          hidden
          onChange={handleFileChange}
        />
        <CloudUploadIcon sx={{ fontSize: 52, color: g.primary, mb: 1.5 }} />
        <Typography variant="h6">Drop PDF or DOCX resumes here</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5, mb: 2.5 }}>
          Select multiple files at once. Identical uploads are deduplicated by SHA-256 hash.
        </Typography>

        <Stack
          direction="row"
          spacing={1.5}
          justifyContent="center"
          flexWrap="wrap"
          onClick={(e) => e.stopPropagation()}
        >
          <Button variant="contained" onClick={() => fileInputRef.current?.click()}>
            Choose Files
          </Button>
          <Button
            variant="outlined"
            startIcon={<AutoAwesomeIcon />}
            onClick={() => setSampleModalOpen(true)}
            disabled={samples.length === 0}
          >
            Try a sample resume
          </Button>
        </Stack>
      </Paper>

      {jobs.length === 0 ? (
        <Paper sx={{ p: 3, backgroundColor: g.surfaceContainer }}>
          <Typography variant="subtitle1">Pipeline stages</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
            1. Extract ordered text blocks (PyMuPDF / python-docx) → 2. Check if OCR fallback is
            needed → 3. Structure with local LM Studio + instructor → 4. Validate skills, dates,
            confidence, and ATS checks.
          </Typography>
        </Paper>
      ) : (
        <Stack spacing={2}>
          <Typography variant="h6">Processing Queue ({jobs.length})</Typography>
          {jobs.map((job) => (
            <Paper key={job.job_id} sx={{ p: 2.5, backgroundColor: g.surface }}>
              <Stack
                direction={{ xs: "column", sm: "row" }}
                justifyContent="space-between"
                alignItems={{ xs: "flex-start", sm: "center" }}
                spacing={1.5}
                sx={{ mb: 2 }}
              >
                <Stack direction="row" spacing={1.25} alignItems="center">
                  <DescriptionIcon sx={{ color: g.secondary }} />
                  <Box>
                    <Typography variant="subtitle1">{job.filename}</Typography>
                    <Typography variant="caption" color="text.secondary">
                      {job.message}
                    </Typography>
                  </Box>
                </Stack>

                <Stack direction="row" spacing={1} alignItems="center">
                  {job.cached && (
                    <Chip
                      size="small"
                      label="SHA-256 CACHED"
                      sx={{ backgroundColor: g.surfaceContainerHigh, color: g.secondary }}
                    />
                  )}
                  <Chip
                    size="small"
                    label={job.status.toUpperCase()}
                    sx={{
                      backgroundColor: g.surfaceContainerHigh,
                      color:
                        job.status === "done"
                          ? g.success
                          : job.status === "failed"
                            ? g.error
                            : g.primary,
                    }}
                  />
                  {job.status === "done" && job.candidate_id && (
                    <Button
                      size="small"
                      variant="contained"
                      endIcon={<OpenInNewIcon fontSize="small" />}
                      onClick={() => onOpenCandidate(job.candidate_id!, job.result)}
                    >
                      Open Review
                    </Button>
                  )}
                </Stack>
              </Stack>

              <Stepper
                activeStep={activeStepIndex(job.stage)}
                alternativeLabel
                sx={{ mb: 2 }}
              >
                {STEPS.map((step) => (
                  <Step key={step.key} completed={job.status === "done" || activeStepIndex(job.stage) > STEPS.indexOf(step)}>
                    <StepLabel error={job.status === "failed" && job.stage === step.key}>
                      {step.label}
                    </StepLabel>
                  </Step>
                ))}
              </Stepper>

              <LinearProgress
                variant="determinate"
                value={job.progress}
                color={job.status === "failed" ? "error" : "primary"}
                sx={{ height: 7, borderRadius: 9999, backgroundColor: g.surfaceContainer }}
              />

              {job.warnings.map((warn, idx) => (
                <Alert key={idx} severity="warning" sx={{ mt: 1.5, borderRadius: 3 }}>
                  {warn}
                </Alert>
              ))}
              {job.error && (
                <Alert severity="error" sx={{ mt: 1.5, borderRadius: 3 }}>
                  {job.error}
                </Alert>
              )}
            </Paper>
          ))}
        </Stack>
      )}

      <Dialog open={sampleModalOpen} onClose={() => setSampleModalOpen(false)} fullWidth maxWidth="sm">
        <DialogTitle>Choose a synthetic sample resume</DialogTitle>
        <DialogContent>
          <List>
            {samples.map((sample) => (
              <ListItemButton
                key={sample.name}
                onClick={() => void handleParseSample(sample.name)}
                sx={{ borderRadius: 3, mb: 0.75, backgroundColor: g.surface }}
              >
                <ListItemText
                  primary={sample.filename}
                  secondary={sample.description}
                  primaryTypographyProps={{ fontWeight: 700 }}
                />
                <Chip size="small" label={sample.file_type.toUpperCase()} />
              </ListItemButton>
            ))}
          </List>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setSampleModalOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
