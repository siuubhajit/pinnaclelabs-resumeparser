import { useEffect, useMemo, useState } from "react";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import HubIcon from "@mui/icons-material/Hub";
import {
  Box,
  Button,
  Checkbox,
  Chip,
  FormControl,
  IconButton,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Skeleton,
  Slider,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import type { CandidateListItem } from "../api/types";

interface CandidatesPageProps {
  globalSearch: string;
  onOpenCandidate: (id: string) => void;
  onMatchSelected: (ids: string[]) => void;
  onDeleteCandidate: (id: string) => Promise<void>;
  onGoUpload: () => void;
}

const QUICK_SKILLS = ["Python", "TypeScript", "React", "FastAPI", "Docker", "SQL", "PostgreSQL"];

export function CandidatesPage({
  globalSearch,
  onOpenCandidate,
  onMatchSelected,
  onDeleteCandidate,
  onGoUpload,
}: CandidatesPageProps) {
  const theme = useTheme();
  const g = theme.gruvbox;

  const [selectedSkill, setSelectedSkill] = useState<string>("");
  const [minYears, setMinYears] = useState<number>(0);
  const [sortBy, setSortBy] = useState<"created_at" | "name" | "experience_years" | "ats_score">(
    "created_at",
  );
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [focusedIndex, setFocusedIndex] = useState<number>(0);

  const { data: candidates = [], isLoading } = useQuery<CandidateListItem[]>({
    queryKey: ["candidates", selectedSkill, minYears, globalSearch, sortBy, order],
    queryFn: () =>
      apiClient.listCandidates({
        skill: selectedSkill || undefined,
        min_years: minYears > 0 ? minYears : undefined,
        q: globalSearch || undefined,
        sort_by: sortBy,
        order,
      }),
  });

  // Collect dynamic skills from results alongside quick filters
  const skillChips = useMemo(() => {
    const set = new Set<string>(QUICK_SKILLS);
    for (const c of candidates) {
      for (const s of c.skills.slice(0, 6)) {
        set.add(s);
      }
    }
    return Array.from(set).slice(0, 14);
  }, [candidates]);

  // j / k keyboard navigation between rows and Enter to open Review
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (candidates.length === 0) return;
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || target?.isContentEditable) {
        return;
      }
      if (event.key === "j") {
        event.preventDefault();
        setFocusedIndex((prev) => Math.min(candidates.length - 1, prev + 1));
      } else if (event.key === "k") {
        event.preventDefault();
        setFocusedIndex((prev) => Math.max(0, prev - 1));
      } else if (event.key === "Enter" && candidates[focusedIndex]) {
        event.preventDefault();
        onOpenCandidate(candidates[focusedIndex].id);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [candidates, focusedIndex, onOpenCandidate]);

  useEffect(() => {
    setFocusedIndex(0);
  }, [candidates.length]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  return (
    <Stack spacing={2.5}>
      <Stack
        direction={{ xs: "column", sm: "row" }}
        justifyContent="space-between"
        alignItems={{ xs: "flex-start", sm: "center" }}
        gap={1.5}
      >
        <Box>
          <Typography variant="h4">Candidates</Typography>
          <Typography variant="body2" color="text.secondary">
            Filter by skill or years of experience. Use <kbd>j</kbd> / <kbd>k</kbd> to step rows and{" "}
            <kbd>Enter</kbd> to open Review.
          </Typography>
        </Box>
        {selectedIds.length > 0 && (
          <Button
            variant="contained"
            startIcon={<HubIcon />}
            onClick={() => onMatchSelected(selectedIds)}
          >
            Match Selected ({selectedIds.length})
          </Button>
        )}
      </Stack>

      <Paper sx={{ p: 2.25 }}>
        <Stack spacing={2}>
          <Stack direction="row" spacing={0.75} flexWrap="wrap" alignItems="center" useFlexGap>
            <Typography variant="caption" color="text.secondary" sx={{ mr: 0.5 }}>
              Skill filter:
            </Typography>
            <Chip
              label="All"
              onClick={() => setSelectedSkill("")}
              sx={{
                backgroundColor: !selectedSkill ? g.primary : g.surfaceContainer,
                color: !selectedSkill
                  ? theme.palette.mode === "dark"
                    ? "#1d2021"
                    : "#fbf1c7"
                  : g.onSurface,
              }}
            />
            {skillChips.map((skill) => {
              const active = selectedSkill.toLowerCase() === skill.toLowerCase();
              return (
                <Chip
                  key={skill}
                  label={skill}
                  onClick={() => setSelectedSkill(active ? "" : skill)}
                  sx={{
                    backgroundColor: active ? g.primary : g.surfaceContainer,
                    color: active
                      ? theme.palette.mode === "dark"
                        ? "#1d2021"
                        : "#fbf1c7"
                      : g.onSurface,
                  }}
                />
              );
            })}
          </Stack>

          <Stack
            direction={{ xs: "column", md: "row" }}
            spacing={3}
            alignItems={{ xs: "stretch", md: "center" }}
          >
            <Box sx={{ minWidth: 230, flex: 1, maxWidth: 320 }}>
              <Typography variant="caption" color="text.secondary">
                Minimum experience:{" "}
                <strong style={{ fontFamily: "'JetBrains Mono', monospace" }}>
                  {minYears} yrs
                </strong>
              </Typography>
              <Slider
                value={minYears}
                min={0}
                max={12}
                step={0.5}
                valueLabelDisplay="auto"
                onChange={(_e, val) => setMinYears(val as number)}
              />
            </Box>

            <Stack direction="row" spacing={1.5} alignItems="center">
              <FormControl size="small" sx={{ minWidth: 165 }}>
                <InputLabel>Sort by</InputLabel>
                <Select
                  label="Sort by"
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(
                      e.target.value as "created_at" | "name" | "experience_years" | "ats_score",
                    )
                  }
                >
                  <MenuItem value="created_at">Newest</MenuItem>
                  <MenuItem value="ats_score">ATS Score</MenuItem>
                  <MenuItem value="experience_years">Experience</MenuItem>
                  <MenuItem value="name">Name</MenuItem>
                </Select>
              </FormControl>

              <FormControl size="small" sx={{ minWidth: 120 }}>
                <InputLabel>Order</InputLabel>
                <Select
                  label="Order"
                  value={order}
                  onChange={(e) => setOrder(e.target.value as "asc" | "desc")}
                >
                  <MenuItem value="desc">Desc</MenuItem>
                  <MenuItem value="asc">Asc</MenuItem>
                </Select>
              </FormControl>
            </Stack>
          </Stack>
        </Stack>
      </Paper>

      {isLoading ? (
        <Skeleton variant="rounded" height={340} />
      ) : candidates.length === 0 ? (
        <Paper sx={{ p: 5, textAlign: "center" }}>
          <Typography variant="h6">No candidates found</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75, mb: 2 }}>
            Upload resumes or adjust your active skill/experience filters.
          </Typography>
          <Button variant="contained" onClick={onGoUpload}>
            Upload a Resume
          </Button>
        </Paper>
      ) : (
        <TableContainer component={Paper} sx={{ maxHeight: "62vh" }}>
          <Table stickyHeader>
            <TableHead>
              <TableRow>
                <TableCell padding="checkbox">
                  <Checkbox
                    checked={candidates.length > 0 && selectedIds.length === candidates.length}
                    indeterminate={
                      selectedIds.length > 0 && selectedIds.length < candidates.length
                    }
                    onChange={(e) =>
                      setSelectedIds(e.target.checked ? candidates.map((c) => c.id) : [])
                    }
                  />
                </TableCell>
                <TableCell>Candidate</TableCell>
                <TableCell>Skills</TableCell>
                <TableCell align="right">Experience</TableCell>
                <TableCell align="right">ATS</TableCell>
                <TableCell>Status</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {candidates.map((cand, idx) => {
                const isFocused = idx === focusedIndex;
                return (
                  <TableRow
                    key={cand.id}
                    hover
                    onClick={() => onOpenCandidate(cand.id)}
                    sx={{
                      cursor: "pointer",
                      backgroundColor: isFocused ? g.surfaceContainer : "transparent",
                    }}
                  >
                    <TableCell padding="checkbox" onClick={(e) => e.stopPropagation()}>
                      <Checkbox
                        checked={selectedIds.includes(cand.id)}
                        onChange={() => toggleSelect(cand.id)}
                      />
                    </TableCell>
                    <TableCell>
                      <Typography variant="subtitle2">
                        {cand.name || cand.filename}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {cand.latest_title ? `${cand.latest_title} · ` : ""}
                        {cand.email || cand.filename}
                      </Typography>
                    </TableCell>
                    <TableCell>
                      <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
                        {cand.skills.slice(0, 4).map((s) => (
                          <Chip
                            key={s}
                            size="small"
                            label={s}
                            sx={{ backgroundColor: g.surfaceContainerHigh }}
                          />
                        ))}
                        {cand.skills.length > 4 && (
                          <Chip
                            size="small"
                            label={`+${cand.skills.length - 4}`}
                            sx={{ backgroundColor: g.surfaceContainer }}
                          />
                        )}
                      </Stack>
                    </TableCell>
                    <TableCell align="right">
                      <Typography sx={{ fontFamily: "'JetBrains Mono', monospace" }}>
                        {cand.experience_years}y
                      </Typography>
                    </TableCell>
                    <TableCell align="right">
                      <Chip
                        size="small"
                        label={cand.ats_score}
                        sx={{
                          backgroundColor: g.surfaceContainerHigh,
                          color:
                            cand.ats_score >= 80
                              ? g.success
                              : cand.ats_score >= 60
                                ? g.primary
                                : g.error,
                        }}
                      />
                    </TableCell>
                    <TableCell>
                      {cand.verified ? (
                        <Chip
                          size="small"
                          icon={<CheckCircleIcon />}
                          label="Verified"
                          sx={{ backgroundColor: g.surfaceContainerHigh, color: g.success }}
                        />
                      ) : (
                        <Chip
                          size="small"
                          label="Needs review"
                          sx={{ backgroundColor: g.surfaceContainer, color: g.primary }}
                        />
                      )}
                    </TableCell>
                    <TableCell align="right" onClick={(e) => e.stopPropagation()}>
                      <IconButton
                        size="small"
                        aria-label={`Delete ${cand.name || cand.filename}`}
                        onClick={() => void onDeleteCandidate(cand.id)}
                      >
                        <DeleteOutlineIcon fontSize="small" />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      )}
    </Stack>
  );
}
