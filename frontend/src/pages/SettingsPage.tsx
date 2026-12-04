import { useEffect, useState } from "react";
import DeleteForeverIcon from "@mui/icons-material/DeleteForever";
import HealthAndSafetyIcon from "@mui/icons-material/HealthAndSafety";
import SaveIcon from "@mui/icons-material/Save";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  FormControl,
  FormControlLabel,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Switch,
  TextField,
  Typography,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../api/client";
import type { HealthResponse, SettingsPayload } from "../api/types";
import type { GruvboxMode } from "../theme/gruvboxTheme";

interface SettingsPageProps {
  themeMode: GruvboxMode;
  onToggleTheme: () => void;
  health: HealthResponse | undefined;
  onRefreshHealth: () => Promise<HealthResponse | undefined>;
  onDeleteAllData: () => Promise<void>;
  onNotify: (msg: string, severity?: "info" | "success" | "warning" | "error") => void;
}

export function SettingsPage({
  themeMode,
  onToggleTheme,
  health,
  onRefreshHealth,
  onDeleteAllData,
  onNotify,
}: SettingsPageProps) {
  const theme = useTheme();
  const g = theme.gruvbox;

  const { data: serverSettings } = useQuery<SettingsPayload>({
    queryKey: ["settings"],
    queryFn: apiClient.getSettings,
  });

  const [form, setForm] = useState<SettingsPayload>({
    lm_studio_url: "http://localhost:1234/v1",
    lm_studio_model: "qwen2.5-3b-instruct",
    lm_studio_embed_model: "nomic-embed-text",
    lm_studio_mode: "json_schema",
  });
  const [testing, setTesting] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  useEffect(() => {
    if (serverSettings) {
      setForm(serverSettings);
    }
  }, [serverSettings]);

  const handleSaveAndTest = async () => {
    setTesting(true);
    try {
      await apiClient.updateSettings(form);
      const status = await onRefreshHealth();
      if (status?.status === "ok") {
        onNotify("Connected to LM Studio with both chat and embedding models loaded.", "success");
      } else if (status?.lm_studio_reachable) {
        onNotify("LM Studio is reachable, but check that both configured models are loaded.", "warning");
      } else {
        onNotify("LM Studio isn't running, start the server and retry.", "error");
      }
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to save settings.", "error");
    } finally {
      setTesting(false);
    }
  };

  return (
    <Stack spacing={3} sx={{ maxWidth: 760 }}>
      <Box>
        <Typography variant="h4">Settings</Typography>
        <Typography variant="body2" color="text.secondary">
          Configure your local LM Studio server, appearance, and stored workspace data.
        </Typography>
      </Box>

      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" sx={{ mb: 2 }}>
          LM Studio Connection
        </Typography>
        <Stack spacing={2}>
          <TextField
            fullWidth
            label="LM Studio URL"
            value={form.lm_studio_url}
            onChange={(e) => setForm({ ...form, lm_studio_url: e.target.value })}
          />
          <TextField
            fullWidth
            label="Chat Model Name"
            value={form.lm_studio_model}
            onChange={(e) => setForm({ ...form, lm_studio_model: e.target.value })}
            helperText="Set context length to at least 8192 inside LM Studio."
          />
          <TextField
            fullWidth
            label="Embedding Model Name"
            value={form.lm_studio_embed_model}
            onChange={(e) => setForm({ ...form, lm_studio_embed_model: e.target.value })}
          />

          <FormControl size="small" fullWidth>
            <InputLabel>Instructor Schema Mode</InputLabel>
            <Select
              label="Instructor Schema Mode"
              value={form.lm_studio_mode}
              onChange={(e) =>
                setForm({ ...form, lm_studio_mode: e.target.value as "json_schema" | "json" })
              }
            >
              <MenuItem value="json_schema">JSON_SCHEMA (strict, auto-falls back to JSON)</MenuItem>
              <MenuItem value="json">JSON (more forgiving)</MenuItem>
            </Select>
          </FormControl>

          <Stack direction="row" spacing={1.5} flexWrap="wrap">
            <Button
              variant="contained"
              startIcon={<SaveIcon />}
              disabled={testing}
              onClick={() => void handleSaveAndTest()}
            >
              Save Settings
            </Button>
            <Button
              variant="outlined"
              startIcon={<HealthAndSafetyIcon />}
              disabled={testing}
              onClick={() => void handleSaveAndTest()}
            >
              {testing ? "Testing..." : "Test connection"}
            </Button>
          </Stack>

          {health && (
            <Alert
              severity={
                health.status === "ok"
                  ? "success"
                  : health.lm_studio_reachable
                    ? "warning"
                    : "error"
              }
              sx={{ borderRadius: 3 }}
            >
              <Stack spacing={0.5}>
                <Typography variant="body2" fontWeight={600}>
                  {health.lm_studio_reachable
                    ? `LM Studio reachable at ${health.lm_studio_url}`
                    : `LM Studio unreachable at ${health.lm_studio_url}`}
                </Typography>
                <Stack direction="row" spacing={1} flexWrap="wrap">
                  <Chip
                    size="small"
                    label={`Chat: ${health.chat_model_loaded ? "loaded" : "missing"}`}
                  />
                  <Chip
                    size="small"
                    label={`Embed: ${health.embed_model_loaded ? "loaded" : "missing"}`}
                  />
                </Stack>
              </Stack>
            </Alert>
          )}
        </Stack>
      </Paper>

      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" sx={{ mb: 1 }}>
          Appearance
        </Typography>
        <FormControlLabel
          control={<Switch checked={themeMode === "light"} onChange={onToggleTheme} />}
          label={`Current theme: Gruvbox ${themeMode === "dark" ? "Dark" : "Light"}`}
        />
      </Paper>

      <Paper
        sx={{
          p: 3,
          border: `1px solid ${g.error}`,
        }}
      >
        <Typography variant="h6" sx={{ color: g.error, mb: 0.75 }}>
          Local Storage & Privacy
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Remove all parsed candidates, job logs, and uploaded resume files from the local SQLite
          database.
        </Typography>
        <Button
          variant="outlined"
          color="error"
          startIcon={<DeleteForeverIcon />}
          onClick={() => setConfirmDeleteOpen(true)}
        >
          Delete all data
        </Button>
      </Paper>

      <Dialog open={confirmDeleteOpen} onClose={() => setConfirmDeleteOpen(false)}>
        <DialogTitle>Delete all local resume data?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            This permanently deletes all parsed candidates, job history, and uploaded PDF/DOCX files
            from your local machine.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmDeleteOpen(false)}>Cancel</Button>
          <Button
            color="error"
            variant="contained"
            onClick={async () => {
              setConfirmDeleteOpen(false);
              await onDeleteAllData();
            }}
          >
            Confirm Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
