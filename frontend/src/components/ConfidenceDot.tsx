import { Box, Tooltip } from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { ConfidenceLevel } from "../api/types";

interface ConfidenceDotProps {
  level?: ConfidenceLevel;
  label?: string;
}

const DESCRIPTIONS: Record<ConfidenceLevel, string> = {
  high: "High confidence: regex-validated or directly found in source text",
  medium: "Medium confidence: normalized or partially matched in source text",
  low: "Low confidence: empty or could not be traced back to source text",
};

export function ConfidenceDot({ level = "medium", label }: ConfidenceDotProps) {
  const theme = useTheme();
  const color =
    level === "high"
      ? theme.gruvbox.success
      : level === "low"
        ? theme.gruvbox.error
        : theme.gruvbox.primary;

  const title = label ? `${label} — ${DESCRIPTIONS[level]}` : DESCRIPTIONS[level];

  return (
    <Tooltip title={title} arrow>
      <Box
        component="span"
        aria-label={title}
        sx={{
          display: "inline-block",
          width: 9,
          height: 9,
          borderRadius: "50%",
          backgroundColor: color,
          flexShrink: 0,
          boxShadow: `0 0 0 2px ${theme.gruvbox.surfaceContainer}`,
        }}
      />
    </Tooltip>
  );
}
