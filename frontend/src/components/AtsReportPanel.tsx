import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { Alert, Box, Chip, Paper, Stack, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { ATSReport } from "../api/types";
import { ScoreRing } from "./ScoreRing";

interface AtsReportPanelProps {
  report: ATSReport;
}

export function AtsReportPanel({ report }: AtsReportPanelProps) {
  const theme = useTheme();
  const g = theme.gruvbox;
  const passedCount = report.checks.filter((c) => c.passed).length;

  return (
    <Stack spacing={2}>
      <Paper
        sx={{
          p: 2,
          backgroundColor: g.surfaceContainer,
          display: "flex",
          alignItems: "center",
          gap: 2.5,
        }}
      >
        <ScoreRing score={report.score} size={92} label="ATS / 100" />
        <Box>
          <Typography variant="subtitle1">ATS Readiness</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            {passedCount} of {report.checks.length} checks passed
          </Typography>
          <Chip
            size="small"
            label={
              report.score >= 80
                ? "Strong ATS Fit"
                : report.score >= 60
                  ? "Needs Tuning"
                  : "High Parsing Risk"
            }
            sx={{
              backgroundColor: g.surfaceContainerHigh,
              color:
                report.score >= 80
                  ? g.success
                  : report.score >= 60
                    ? g.primary
                    : g.error,
            }}
          />
        </Box>
      </Paper>

      <Stack spacing={1.25}>
        {report.checks.map((check) => (
          <Paper
            key={check.id}
            sx={{
              p: 1.5,
              backgroundColor: g.surfaceContainer,
              borderLeft: `4px solid ${check.passed ? g.success : g.error}`,
            }}
          >
            <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}>
              <Stack direction="row" spacing={1} alignItems="center">
                {check.passed ? (
                  <CheckCircleOutlineIcon sx={{ fontSize: 18, color: g.success }} />
                ) : (
                  <ErrorOutlineIcon sx={{ fontSize: 18, color: g.error }} />
                )}
                <Typography variant="subtitle2">{check.label}</Typography>
              </Stack>
              <Chip
                size="small"
                label={`${check.score}/${check.max_score}`}
                sx={{
                  backgroundColor: g.surfaceContainerHigh,
                  color: check.passed ? g.success : g.primary,
                }}
              />
            </Stack>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
              {check.message}
            </Typography>
            {!check.passed && check.suggestion && (
              <Typography
                variant="caption"
                sx={{
                  display: "block",
                  mt: 0.75,
                  color: g.primary,
                  fontWeight: 600,
                }}
              >
                Fix: {check.suggestion}
              </Typography>
            )}
          </Paper>
        ))}
      </Stack>

      <Alert
        severity="info"
        sx={{
          borderRadius: 3,
          backgroundColor: g.surfaceContainer,
          color: g.onSurfaceMuted,
          "& .MuiAlert-icon": { color: g.secondary },
        }}
      >
        <Typography variant="caption">{report.heuristic_note}</Typography>
      </Alert>
    </Stack>
  );
}
