import { useEffect, useState } from "react";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import {
  Alert,
  Box,
  Button,
  Chip,
  Grid2 as Grid,
  LinearProgress,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import type { CandidateListItem, MatchResponse } from "../api/types";
import { ScoreRing } from "../components/ScoreRing";

interface MatchPageProps {
  initialSelectedIds: string[];
  onOpenCandidate: (id: string) => void;
  onNotify: (msg: string, severity?: "info" | "success" | "warning" | "error") => void;
}

const SAMPLE_JD = `We are hiring a Backend / Full-Stack Engineer (2+ years of experience).
Required skills: Python, FastAPI, SQLite or PostgreSQL, React, TypeScript, Docker, Pytest, and Git.
Experience building document processing pipelines, REST APIs, and local LLM integrations is a strong plus.`;

export function MatchPage({
  initialSelectedIds,
  onOpenCandidate,
  onNotify,
}: MatchPageProps) {
  const theme = useTheme();
  const g = theme.gruvbox;

  const { data: candidates = [] } = useQuery<CandidateListItem[]>({
    queryKey: ["candidates-for-match"],
    queryFn: () => apiClient.listCandidates(),
  });

  const [selectedIds, setSelectedIds] = useState<string[]>(initialSelectedIds);
  const [jdText, setJdText] = useState<string>(SAMPLE_JD);
  const [loading, setLoading] = useState(false);
  const [matchResult, setMatchResult] = useState<MatchResponse | null>(null);
  const [activeResultId, setActiveResultId] = useState<string | null>(null);

  useEffect(() => {
    if (initialSelectedIds.length > 0) {
      setSelectedIds(initialSelectedIds);
    } else if (selectedIds.length === 0 && candidates.length > 0) {
      setSelectedIds([candidates[0].id]);
    }
  }, [initialSelectedIds, candidates, selectedIds.length]);

  const toggleCandidate = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleRunMatch = async () => {
    if (selectedIds.length === 0) {
      onNotify("Select at least one candidate to score.", "warning");
      return;
    }
    if (jdText.trim().length < 10) {
      onNotify("Paste a job description first.", "warning");
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.matchCandidates(selectedIds, jdText);
      setMatchResult(res);
      setActiveResultId(res.results[0]?.candidate_id ?? null);
    } catch (err) {
      onNotify(
        err instanceof Error
          ? err.message
          : "LM Studio isn't running, start the server and retry.",
        "error",
      );
    } finally {
      setLoading(false);
    }
  };

  const activeResult =
    matchResult?.results.find((r) => r.candidate_id === activeResultId) ??
    matchResult?.results[0] ??
    null;

  return (
    <Stack spacing={2.5}>
      <Box>
        <Typography variant="h4">Job Matching</Typography>
        <Typography variant="body2" color="text.secondary">
          Combines skill coverage (50%), LM Studio embedding cosine similarity (30%), and experience
          fit (20%).
        </Typography>
      </Box>

      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, md: 5 }}>
          <Paper sx={{ p: 2.5, height: "100%", display: "flex", flexDirection: "column", gap: 2 }}>
            <Box>
              <Typography variant="subtitle1" sx={{ mb: 1 }}>
                Select Candidates ({selectedIds.length})
              </Typography>
              {candidates.length === 0 ? (
                <Alert severity="info" sx={{ borderRadius: 3 }}>
                  No candidates stored yet. Upload a resume first.
                </Alert>
              ) : (
                <Stack direction="row" flexWrap="wrap" gap={0.75}>
                  {candidates.map((cand) => {
                    const selected = selectedIds.includes(cand.id);
                    return (
                      <Chip
                        key={cand.id}
                        label={cand.name || cand.filename}
                        onClick={() => toggleCandidate(cand.id)}
                        sx={{
                          backgroundColor: selected ? g.primary : g.surfaceContainer,
                          color: selected
                            ? theme.palette.mode === "dark"
                              ? "#1d2021"
                              : "#fbf1c7"
                            : g.onSurface,
                        }}
                      />
                    );
                  })}
                </Stack>
              )}
            </Box>

            <TextField
              fullWidth
              multiline
              minRows={12}
              label="Paste Job Description"
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
            />

            <Button
              variant="contained"
              size="large"
              startIcon={<PlayArrowIcon />}
              disabled={loading || candidates.length === 0}
              onClick={() => void handleRunMatch()}
            >
              {loading ? "Scoring with LM Studio..." : "Score Candidates"}
            </Button>
          </Paper>
        </Grid>

        <Grid size={{ xs: 12, md: 7 }}>
          {!matchResult || !activeResult ? (
            <Paper sx={{ p: 5, textAlign: "center", height: "100%" }}>
              <Typography variant="h6">Ready to match</Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Pick one or more candidates, paste a job description on the left, and click{" "}
                <strong>Score Candidates</strong>.
              </Typography>
            </Paper>
          ) : (
            <Stack spacing={2}>
              {matchResult.results.length > 1 && (
                <Paper sx={{ p: 2 }}>
                  <Typography variant="subtitle2" sx={{ mb: 1.25 }}>
                    Ranked Candidates ({matchResult.results.length})
                  </Typography>
                  <Stack spacing={1}>
                    {matchResult.results.map((item, idx) => {
                      const active = item.candidate_id === activeResult.candidate_id;
                      return (
                        <Paper
                          key={item.candidate_id}
                          onClick={() => setActiveResultId(item.candidate_id)}
                          sx={{
                            p: 1.5,
                            cursor: "pointer",
                            backgroundColor: active ? g.surfaceContainerHigh : g.surfaceContainer,
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                          }}
                        >
                          <Stack direction="row" spacing={1.5} alignItems="center">
                            <Chip size="small" label={`#${idx + 1}`} />
                            <Typography variant="subtitle2">
                              {item.candidate_name || item.candidate_id}
                            </Typography>
                          </Stack>
                          <Chip
                            size="small"
                            label={`${item.overall_score}%`}
                            sx={{ color: g.primary, backgroundColor: g.surface }}
                          />
                        </Paper>
                      );
                    })}
                  </Stack>
                </Paper>
              )}

              <Paper sx={{ p: 2.5 }}>
                <Stack
                  direction={{ xs: "column", sm: "row" }}
                  spacing={3}
                  alignItems={{ xs: "flex-start", sm: "center" }}
                  justifyContent="space-between"
                >
                  <Stack direction="row" spacing={2.5} alignItems="center">
                    <ScoreRing score={activeResult.overall_score} size={108} label="MATCH %" />
                    <Box>
                      <Typography variant="h5">
                        {activeResult.candidate_name || activeResult.candidate_id}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        Target role: {matchResult.jd_role || "Job Description"}
                        {matchResult.jd_min_years ? ` (${matchResult.jd_min_years}+ yrs)` : ""}
                      </Typography>
                      <Button
                        size="small"
                        sx={{ mt: 1, pl: 0 }}
                        onClick={() => onOpenCandidate(activeResult.candidate_id)}
                      >
                        Open in Review →
                      </Button>
                    </Box>
                  </Stack>
                </Stack>

                <Stack spacing={1.25} sx={{ mt: 2.5 }}>
                  {[
                    { label: "Skill coverage (50%)", val: activeResult.skill_score, color: g.success },
                    {
                      label: "Semantic similarity (30%)",
                      val: activeResult.semantic_score,
                      color: g.secondary,
                    },
                    { label: "Experience fit (20%)", val: activeResult.experience_score, color: g.primary },
                  ].map((part) => (
                    <Box key={part.label}>
                      <Stack direction="row" justifyContent="space-between" sx={{ mb: 0.4 }}>
                        <Typography variant="caption" color="text.secondary">
                          {part.label}
                        </Typography>
                        <Typography variant="caption" sx={{ fontFamily: "'JetBrains Mono', monospace" }}>
                          {part.val}%
                        </Typography>
                      </Stack>
                      <LinearProgress
                        variant="determinate"
                        value={part.val}
                        sx={{
                          height: 7,
                          borderRadius: 9999,
                          backgroundColor: g.surfaceContainer,
                          "& .MuiLinearProgress-bar": { backgroundColor: part.color },
                        }}
                      />
                    </Box>
                  ))}
                </Stack>
              </Paper>

              <Grid container spacing={2}>
                <Grid size={{ xs: 12, sm: 6 }}>
                  <Paper sx={{ p: 2, height: "100%" }}>
                    <Typography variant="subtitle2" sx={{ mb: 1, color: g.success }}>
                      Matched Skills ({activeResult.matched_skills.length})
                    </Typography>
                    <Stack direction="row" flexWrap="wrap" gap={0.75}>
                      {activeResult.matched_skills.length === 0 ? (
                        <Typography variant="caption" color="text.secondary">
                          No required JD skills matched yet.
                        </Typography>
                      ) : (
                        activeResult.matched_skills.map((skill) => (
                          <Chip
                            key={skill}
                            size="small"
                            label={skill}
                            sx={{
                              backgroundColor: g.surfaceContainer,
                              color: g.success,
                              border: `1px solid ${g.success}`,
                            }}
                          />
                        ))
                      )}
                    </Stack>
                  </Paper>
                </Grid>

                <Grid size={{ xs: 12, sm: 6 }}>
                  <Paper sx={{ p: 2, height: "100%" }}>
                    <Typography variant="subtitle2" sx={{ mb: 1, color: g.error }}>
                      Missing Skills ({activeResult.missing_skills.length})
                    </Typography>
                    <Stack direction="row" flexWrap="wrap" gap={0.75}>
                      {activeResult.missing_skills.length === 0 ? (
                        <Typography variant="caption" color="text.secondary">
                          All detected JD skills are covered.
                        </Typography>
                      ) : (
                        activeResult.missing_skills.map((skill) => (
                          <Chip
                            key={skill}
                            size="small"
                            label={skill}
                            sx={{
                              backgroundColor: g.surfaceContainer,
                              color: g.error,
                              border: `1px solid ${g.error}`,
                            }}
                          />
                        ))
                      )}
                    </Stack>
                  </Paper>
                </Grid>
              </Grid>

              <Paper sx={{ p: 2.25 }}>
                <Typography variant="subtitle2" sx={{ mb: 1 }}>
                  Concrete Suggestions
                </Typography>
                <Stack spacing={0.75}>
                  {activeResult.suggestions.map((tip, idx) => (
                    <Typography key={idx} variant="body2" color="text.secondary">
                      • {tip}
                    </Typography>
                  ))}
                </Stack>
              </Paper>
            </Stack>
          )}
        </Grid>
      </Grid>
    </Stack>
  );
}
