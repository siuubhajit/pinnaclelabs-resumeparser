import { useEffect, useMemo, useRef, useState } from "react";
import NavigateBeforeIcon from "@mui/icons-material/NavigateBefore";
import NavigateNextIcon from "@mui/icons-material/NavigateNext";
import ZoomInIcon from "@mui/icons-material/ZoomIn";
import ZoomOutIcon from "@mui/icons-material/ZoomOut";
import {
  Box,
  Chip,
  IconButton,
  Paper,
  Skeleton,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";
import type { SourceSpan } from "../api/types";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

interface DocumentPreviewProps {
  fileUrl: string;
  fileType: "pdf" | "docx";
  filename: string;
  rawText: string;
  activeField: string | null;
  activeSpan: SourceSpan | null;
  activeSearchText: string | null;
  ocrUsed?: boolean;
}

export function DocumentPreview({
  fileUrl,
  fileType,
  filename,
  rawText,
  activeField,
  activeSpan,
  activeSearchText,
  ocrUsed,
}: DocumentPreviewProps) {
  const theme = useTheme();
  const g = theme.gruvbox;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [viewMode, setViewMode] = useState<"document" | "text">(
    fileType === "pdf" ? "document" : "text",
  );
  const [numPages, setNumPages] = useState<number>(1);
  const [pageNumber, setPageNumber] = useState<number>(1);
  const [scale, setScale] = useState<number>(1);
  const [containerWidth, setContainerWidth] = useState<number>(420);
  const [pdfError, setPdfError] = useState<boolean>(false);

  useEffect(() => {
    setViewMode(fileType === "pdf" ? "document" : "text");
    setPageNumber(1);
    setPdfError(false);
  }, [fileUrl, fileType]);

  useEffect(() => {
    if (activeSpan?.page && activeSpan.page >= 1 && activeSpan.page <= numPages) {
      setPageNumber(activeSpan.page);
    }
  }, [activeSpan, numPages]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width && width > 120) {
        setContainerWidth(Math.floor(width - 28));
      }
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const renderedWidth = Math.max(240, Math.round(containerWidth * scale));

  const highlightOverlay = useMemo(() => {
    if (
      !activeSpan ||
      !activeSpan.bbox ||
      activeSpan.bbox.length < 4 ||
      activeSpan.page !== pageNumber ||
      !activeSpan.page_width ||
      !activeSpan.page_height
    ) {
      return null;
    }
    const [x0, y0, x1, y1] = activeSpan.bbox;
    const ratio = renderedWidth / activeSpan.page_width;
    return {
      left: x0 * ratio,
      top: y0 * ratio,
      width: Math.max(24, (x1 - x0) * ratio),
      height: Math.max(16, (y1 - y0) * ratio),
    };
  }, [activeSpan, pageNumber, renderedWidth]);

  const highlightedTextNodes = useMemo(() => {
    const needle = (activeSearchText || activeSpan?.text || "").trim();
    if (!needle || needle.length < 2) {
      return rawText;
    }
    const escaped = needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const regex = new RegExp(`(${escaped})`, "gi");
    const parts = rawText.split(regex);
    return parts.map((part, idx) =>
      idx % 2 === 1 ? (
        <Box
          component="mark"
          key={idx}
          sx={{
            backgroundColor: g.primary,
            color: theme.palette.mode === "dark" ? "#1d2021" : "#fbf1c7",
            px: 0.5,
            borderRadius: 1,
            fontWeight: 700,
          }}
        >
          {part}
        </Box>
      ) : (
        <span key={idx}>{part}</span>
      ),
    );
  }, [rawText, activeSearchText, activeSpan, g.primary, theme.palette.mode]);

  return (
    <Paper
      sx={{
        p: 2,
        height: "100%",
        display: "flex",
        flexDirection: "column",
        gap: 1.5,
      }}
    >
      <Stack direction="row" justifyContent="space-between" alignItems="center" flexWrap="wrap" gap={1}>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="subtitle2" noWrap>
            {filename}
          </Typography>
          <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 0.5 }}>
            <Chip size="small" label={fileType.toUpperCase()} sx={{ backgroundColor: g.surfaceContainerHigh }} />
            {ocrUsed && (
              <Chip
                size="small"
                label="OCR"
                sx={{ backgroundColor: g.surfaceContainerHigh, color: g.primary }}
              />
            )}
            {activeField && (
              <Chip
                size="small"
                label={`Source: ${activeField}`}
                sx={{ backgroundColor: g.surfaceContainerHigh, color: g.secondary }}
              />
            )}
          </Stack>
        </Box>

        <ToggleButtonGroup
          size="small"
          exclusive
          value={viewMode}
          onChange={(_e, next) => {
            if (next) setViewMode(next);
          }}
        >
          <ToggleButton value="document" disabled={fileType !== "pdf" || pdfError}>
            PDF
          </ToggleButton>
          <ToggleButton value="text">Text</ToggleButton>
        </ToggleButtonGroup>
      </Stack>

      {viewMode === "document" && fileType === "pdf" && !pdfError ? (
        <>
          <Stack
            direction="row"
            justifyContent="space-between"
            alignItems="center"
            sx={{
              px: 1.25,
              py: 0.5,
              borderRadius: 9999,
              backgroundColor: g.surfaceContainer,
            }}
          >
            <Stack direction="row" alignItems="center" spacing={0.5}>
              <IconButton
                size="small"
                aria-label="Previous page"
                disabled={pageNumber <= 1}
                onClick={() => setPageNumber((p) => Math.max(1, p - 1))}
              >
                <NavigateBeforeIcon fontSize="small" />
              </IconButton>
              <Typography
                variant="caption"
                sx={{ fontFamily: "'JetBrains Mono', monospace", px: 0.5 }}
              >
                {pageNumber} / {numPages}
              </Typography>
              <IconButton
                size="small"
                aria-label="Next page"
                disabled={pageNumber >= numPages}
                onClick={() => setPageNumber((p) => Math.min(numPages, p + 1))}
              >
                <NavigateNextIcon fontSize="small" />
              </IconButton>
            </Stack>

            <Stack direction="row" alignItems="center" spacing={0.5}>
              <IconButton
                size="small"
                aria-label="Zoom out"
                onClick={() => setScale((s) => Math.max(0.7, Number((s - 0.15).toFixed(2))))}
              >
                <ZoomOutIcon fontSize="small" />
              </IconButton>
              <Typography variant="caption" sx={{ fontFamily: "'JetBrains Mono', monospace" }}>
                {Math.round(scale * 100)}%
              </Typography>
              <IconButton
                size="small"
                aria-label="Zoom in"
                onClick={() => setScale((s) => Math.min(1.75, Number((s + 0.15).toFixed(2))))}
              >
                <ZoomInIcon fontSize="small" />
              </IconButton>
            </Stack>
          </Stack>

          <Box
            ref={containerRef}
            sx={{
              flex: 1,
              minHeight: 460,
              maxHeight: "72vh",
              overflow: "auto",
              p: 1.5,
              borderRadius: 3,
              backgroundColor: g.background,
              display: "flex",
              justifyContent: "center",
              alignItems: "flex-start",
            }}
          >
            <Box sx={{ position: "relative", display: "inline-block" }}>
              <Document
                file={fileUrl}
                onLoadSuccess={({ numPages: total }) => setNumPages(total || 1)}
                onLoadError={() => {
                  setPdfError(true);
                  setViewMode("text");
                }}
                loading={<Skeleton variant="rounded" width={renderedWidth} height={540} />}
              >
                <Page
                  pageNumber={pageNumber}
                  width={renderedWidth}
                  renderAnnotationLayer={false}
                  renderTextLayer={true}
                />
              </Document>
              {highlightOverlay && (
                <Box
                  aria-label="Source highlight"
                  sx={{
                    position: "absolute",
                    left: highlightOverlay.left,
                    top: highlightOverlay.top,
                    width: highlightOverlay.width,
                    height: highlightOverlay.height,
                    backgroundColor: "rgba(250, 189, 47, 0.28)",
                    border: `2px solid ${g.primary}`,
                    borderRadius: 1,
                    pointerEvents: "none",
                    transition: "all 200ms ease",
                  }}
                />
              )}
            </Box>
          </Box>
        </>
      ) : (
        <Box
          ref={containerRef}
          sx={{
            flex: 1,
            minHeight: 460,
            maxHeight: "74vh",
            overflow: "auto",
            p: 2,
            borderRadius: 3,
            backgroundColor: g.background,
            border: `1px solid ${g.surfaceContainerHigh}`,
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: "0.78rem",
            lineHeight: 1.6,
            whiteSpace: "pre-wrap",
          }}
        >
          {highlightedTextNodes || (
            <Typography variant="body2" color="text.secondary">
              No extracted text available.
            </Typography>
          )}
        </Box>
      )}
    </Paper>
  );
}
