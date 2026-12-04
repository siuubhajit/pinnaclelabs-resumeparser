import { Fragment, useState } from "react";
import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import CheckIcon from "@mui/icons-material/Check";
import { Box, Button, Stack, Typography } from "@mui/material";
import { useTheme } from "@mui/material/styles";

interface JsonViewerProps {
  data: unknown;
}

export function JsonViewer({ data }: JsonViewerProps) {
  const theme = useTheme();
  const [copied, setCopied] = useState(false);
  const g = theme.gruvbox;

  const renderValue = (val: unknown, indent: number): JSX.Element => {
    const pad = "  ".repeat(indent);
    const nextPad = "  ".repeat(indent + 1);

    if (val === null) {
      return <span style={{ color: g.outline }}>null</span>;
    }
    if (typeof val === "boolean") {
      return <span style={{ color: g.booleanOrange }}>{String(val)}</span>;
    }
    if (typeof val === "number") {
      return <span style={{ color: g.tertiary }}>{String(val)}</span>;
    }
    if (typeof val === "string") {
      return <span style={{ color: g.success }}>{JSON.stringify(val)}</span>;
    }
    if (Array.isArray(val)) {
      if (val.length === 0) {
        return <span style={{ color: g.onSurfaceMuted }}>[]</span>;
      }
      return (
        <>
          <span style={{ color: g.onSurfaceMuted }}>[</span>
          {"\n"}
          {val.map((item, idx) => (
            <Fragment key={idx}>
              {nextPad}
              {renderValue(item, indent + 1)}
              {idx < val.length - 1 ? <span style={{ color: g.onSurfaceMuted }}>,</span> : null}
              {"\n"}
            </Fragment>
          ))}
          {pad}
          <span style={{ color: g.onSurfaceMuted }}>]</span>
        </>
      );
    }
    if (typeof val === "object") {
      const entries = Object.entries(val as Record<string, unknown>);
      if (entries.length === 0) {
        return <span style={{ color: g.onSurfaceMuted }}>{"{}"}</span>;
      }
      return (
        <>
          <span style={{ color: g.onSurfaceMuted }}>{"{"}</span>
          {"\n"}
          {entries.map(([key, child], idx) => (
            <Fragment key={key}>
              {nextPad}
              <span style={{ color: g.secondary }}>{JSON.stringify(key)}</span>
              <span style={{ color: g.onSurfaceMuted }}>: </span>
              {renderValue(child, indent + 1)}
              {idx < entries.length - 1 ? <span style={{ color: g.onSurfaceMuted }}>,</span> : null}
              {"\n"}
            </Fragment>
          ))}
          {pad}
          <span style={{ color: g.onSurfaceMuted }}>{"}"}</span>
        </>
      );
    }
    return <span>{String(val)}</span>;
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(JSON.stringify(data, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <Box>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1.5 }}>
        <Typography variant="caption" color="text.secondary" sx={{ fontFamily: "'JetBrains Mono', monospace" }}>
          VALIDATED JSON CONTRACT
        </Typography>
        <Button
          size="small"
          variant="outlined"
          startIcon={copied ? <CheckIcon fontSize="small" /> : <ContentCopyIcon fontSize="small" />}
          onClick={handleCopy}
        >
          {copied ? "Copied" : "Copy JSON"}
        </Button>
      </Stack>

      <Box
        component="pre"
        sx={{
          m: 0,
          p: 2,
          borderRadius: 3,
          backgroundColor: g.background,
          border: `1px solid ${g.surfaceContainerHigh}`,
          fontFamily: "'JetBrains Mono', monospace",
          fontSize: "0.78rem",
          lineHeight: 1.55,
          overflowX: "auto",
          maxHeight: 540,
          overflowY: "auto",
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
        }}
      >
        {renderValue(data, 0)}
      </Box>
    </Box>
  );
}
