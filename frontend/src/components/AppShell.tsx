import { ReactNode, useEffect, useRef } from "react";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import DarkModeIcon from "@mui/icons-material/DarkMode";
import FactCheckIcon from "@mui/icons-material/FactCheck";
import HubIcon from "@mui/icons-material/Hub";
import LightModeIcon from "@mui/icons-material/LightMode";
import PeopleAltIcon from "@mui/icons-material/PeopleAlt";
import SearchIcon from "@mui/icons-material/Search";
import SettingsIcon from "@mui/icons-material/Settings";
import {
  AppBar,
  Box,
  Chip,
  Drawer,
  IconButton,
  InputAdornment,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Stack,
  TextField,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import type { HealthResponse } from "../api/types";
import type { GruvboxMode } from "../theme/gruvboxTheme";

export type NavTab = "upload" | "review" | "candidates" | "match" | "settings";

interface AppShellProps {
  activeTab: NavTab;
  onNavigate: (tab: NavTab) => void;
  hasActiveCandidate: boolean;
  globalSearch: string;
  onGlobalSearchChange: (val: string) => void;
  onGlobalSearchSubmit: () => void;
  themeMode: GruvboxMode;
  onToggleTheme: () => void;
  health: HealthResponse | undefined;
  children: ReactNode;
}

const RAIL_WIDTH = 92;

export function AppShell({
  activeTab,
  onNavigate,
  hasActiveCandidate,
  globalSearch,
  onGlobalSearchChange,
  onGlobalSearchSubmit,
  themeMode,
  onToggleTheme,
  health,
  children,
}: AppShellProps) {
  const theme = useTheme();
  const g = theme.gruvbox;
  const isCompact = useMediaQuery(theme.breakpoints.down("md"));
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) {
        return;
      }
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || target?.isContentEditable) {
        return;
      }
      event.preventDefault();
      searchInputRef.current?.focus();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const navItems: Array<{ id: NavTab; label: string; icon: JSX.Element; disabled?: boolean }> = [
    { id: "upload", label: "Upload", icon: <CloudUploadIcon /> },
    {
      id: "review",
      label: "Review",
      icon: <FactCheckIcon />,
      disabled: !hasActiveCandidate,
    },
    { id: "candidates", label: "Candidates", icon: <PeopleAltIcon /> },
    { id: "match", label: "Match", icon: <HubIcon /> },
    { id: "settings", label: "Settings", icon: <SettingsIcon /> },
  ];

  const isServerUp = health?.lm_studio_reachable ?? false;
  const chipLabel = !health
    ? "Checking LM Studio..."
    : isServerUp
      ? health.chat_model
      : "LM Studio offline";
  const chipColor = !health
    ? g.outline
    : isServerUp
      ? health.chat_model_loaded
        ? g.success
        : g.primary
      : g.error;

  const railContent = (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        py: 2,
        px: 1,
        backgroundColor: g.surface,
      }}
    >
      <Box
        component="img"
        src="/icon.png"
        alt="Resume Parser"
        sx={{
          width: 44,
          height: 44,
          borderRadius: "14px",
          objectFit: "cover",
          mb: 2.5,
          display: "block",
        }}
      />
      <List sx={{ width: "100%", display: "flex", flexDirection: "column", gap: 0.75 }}>
        {navItems.map((item) => {
          const selected = activeTab === item.id;
          return (
            <ListItemButton
              key={item.id}
              selected={selected}
              disabled={item.disabled}
              onClick={() => onNavigate(item.id)}
              sx={{
                flexDirection: "column",
                borderRadius: 4,
                py: 1.1,
                px: 0.5,
                "&.Mui-selected": {
                  backgroundColor: g.surfaceContainerHigh,
                  color: g.primary,
                  "& .MuiListItemIcon-root": { color: g.primary },
                },
              }}
            >
              <ListItemIcon
                sx={{
                  minWidth: 0,
                  mb: 0.4,
                  color: selected ? g.primary : g.onSurfaceMuted,
                }}
              >
                {item.icon}
              </ListItemIcon>
              <ListItemText
                primary={item.label}
                primaryTypographyProps={{
                  variant: "caption",
                  fontWeight: selected ? 700 : 500,
                  fontSize: "0.7rem",
                  textAlign: "center",
                }}
              />
            </ListItemButton>
          );
        })}
      </List>
    </Box>
  );

  return (
    <Box sx={{ display: "flex", minHeight: "100vh", backgroundColor: g.background }}>
      {!isCompact && (
        <Drawer
          variant="permanent"
          sx={{
            width: RAIL_WIDTH,
            flexShrink: 0,
            "& .MuiDrawer-paper": {
              width: RAIL_WIDTH,
              border: "none",
              borderRight: `1px solid ${g.surfaceContainerHigh}`,
              borderRadius: 0,
            },
          }}
        >
          {railContent}
        </Drawer>
      )}

      <Box sx={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <AppBar
          position="sticky"
          sx={{
            backgroundColor: g.surface,
            borderRadius: 0,
            border: "none",
            borderBottom: `1px solid ${g.surfaceContainerHigh}`,
          }}
        >
          <Toolbar sx={{ gap: 2, justifyContent: "space-between", flexWrap: "wrap", py: 1 }}>
            <Stack direction="row" alignItems="center" spacing={1.5}>
              <Box
                component="img"
                src="/icon.png"
                alt="Resume Parser"
                sx={{
                  width: 28,
                  height: 28,
                  borderRadius: "8px",
                  objectFit: "cover",
                  display: { xs: "inline-block", md: "none" },
                }}
              />
              <Typography variant="h6" sx={{ color: g.onSurface }}>
                Resume Parser
              </Typography>
              <Typography
                variant="caption"
                sx={{
                  display: { xs: "none", sm: "inline-flex" },
                  fontFamily: "'JetBrains Mono', monospace",
                  color: g.secondary,
                  backgroundColor: g.surfaceContainer,
                  px: 1.2,
                  py: 0.35,
                  borderRadius: 9999,
                }}
              >
                100% LOCAL
              </Typography>
            </Stack>

            <TextField
              inputRef={searchInputRef}
              value={globalSearch}
              onChange={(e) => onGlobalSearchChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  onGlobalSearchSubmit();
                }
              }}
              placeholder="Search candidates, skills, companies... (press /)"
              sx={{ width: { xs: "100%", sm: 340, md: 420 }, order: { xs: 3, sm: 2 } }}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <SearchIcon fontSize="small" sx={{ color: g.onSurfaceMuted }} />
                  </InputAdornment>
                ),
              }}
            />

            <Stack direction="row" alignItems="center" spacing={1} sx={{ order: { xs: 2, sm: 3 } }}>
              <Tooltip
                title={
                  health
                    ? `URL: ${health.lm_studio_url} | Embed: ${health.embed_model} (${health.embed_model_loaded ? "loaded" : "not loaded"})`
                    : "Checking LM Studio status"
                }
              >
                <Chip
                  label={chipLabel}
                  onClick={() => onNavigate("settings")}
                  sx={{
                    backgroundColor: g.surfaceContainer,
                    border: `1px solid ${chipColor}`,
                    color: chipColor,
                    cursor: "pointer",
                  }}
                />
              </Tooltip>

              <Tooltip title={`Switch to ${themeMode === "dark" ? "Gruvbox Light" : "Gruvbox Dark"}`}>
                <IconButton
                  onClick={onToggleTheme}
                  aria-label="Toggle color theme"
                  sx={{
                    backgroundColor: g.surfaceContainer,
                    color: g.primary,
                    "&:hover": { backgroundColor: g.surfaceContainerHigh },
                  }}
                >
                  {themeMode === "dark" ? <LightModeIcon /> : <DarkModeIcon />}
                </IconButton>
              </Tooltip>
            </Stack>
          </Toolbar>

          {isCompact && (
            <Stack
              direction="row"
              spacing={0.5}
              sx={{
                px: 1.5,
                pb: 1,
                overflowX: "auto",
              }}
            >
              {navItems.map((item) => (
                <Chip
                  key={item.id}
                  icon={item.icon}
                  label={item.label}
                  disabled={item.disabled}
                  onClick={() => onNavigate(item.id)}
                  sx={{
                    backgroundColor:
                      activeTab === item.id ? g.surfaceContainerHigh : g.surfaceContainer,
                    color: activeTab === item.id ? g.primary : g.onSurface,
                  }}
                />
              ))}
            </Stack>
          )}
        </AppBar>

        <Box component="main" sx={{ flex: 1, p: { xs: 2, md: 3 }, maxWidth: 1600, width: "100%", mx: "auto" }}>
          {children}
        </Box>
      </Box>
    </Box>
  );
}
