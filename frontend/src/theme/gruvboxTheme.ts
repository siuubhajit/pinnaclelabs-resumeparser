import { createTheme, Theme } from "@mui/material/styles";

export type GruvboxMode = "dark" | "light";

export interface GruvboxTokens {
  background: string;
  surface: string;
  surfaceContainer: string;
  surfaceContainerHigh: string;
  onSurface: string;
  onSurfaceMuted: string;
  primary: string;
  secondary: string;
  tertiary: string;
  error: string;
  success: string;
  booleanOrange: string;
  outline: string;
}

export const GRUVBOX_TOKENS: Record<GruvboxMode, GruvboxTokens> = {
  dark: {
    background: "#1d2021",
    surface: "#282828",
    surfaceContainer: "#3c3836",
    surfaceContainerHigh: "#504945",
    onSurface: "#ebdbb2",
    onSurfaceMuted: "#bdae93",
    primary: "#fabd2f",
    secondary: "#8ec07c",
    tertiary: "#d3869b",
    error: "#fb4934",
    success: "#b8bb26",
    booleanOrange: "#fe8019",
    outline: "#928374",
  },
  light: {
    background: "#fbf1c7",
    surface: "#f2e5bc",
    surfaceContainer: "#ebdbb2",
    surfaceContainerHigh: "#d5c4a1",
    onSurface: "#3c3836",
    onSurfaceMuted: "#665c54",
    primary: "#b57614",
    secondary: "#427b58",
    tertiary: "#8f3f71",
    error: "#9d0006",
    success: "#79740e",
    booleanOrange: "#af3a03",
    outline: "#7c6f64",
  },
};

declare module "@mui/material/styles" {
  interface Theme {
    gruvbox: GruvboxTokens;
  }
  interface ThemeOptions {
    gruvbox?: GruvboxTokens;
  }
}

export function buildGruvboxTheme(mode: GruvboxMode): Theme {
  const t = GRUVBOX_TOKENS[mode];

  return createTheme({
    gruvbox: t,
    palette: {
      mode,
      background: {
        default: t.background,
        paper: t.surface,
      },
      primary: {
        main: t.primary,
        contrastText: mode === "dark" ? "#1d2021" : "#fbf1c7",
      },
      secondary: {
        main: t.secondary,
        contrastText: mode === "dark" ? "#1d2021" : "#fbf1c7",
      },
      error: {
        main: t.error,
      },
      success: {
        main: t.success,
      },
      warning: {
        main: t.booleanOrange,
      },
      info: {
        main: t.tertiary,
      },
      text: {
        primary: t.onSurface,
        secondary: t.onSurfaceMuted,
      },
      divider: t.outline,
    },
    typography: {
      fontFamily: "'Manrope', system-ui, -apple-system, sans-serif",
      h4: { fontWeight: 700, letterSpacing: "-0.02em" },
      h5: { fontWeight: 700, letterSpacing: "-0.015em" },
      h6: { fontWeight: 700, letterSpacing: "-0.01em" },
      subtitle1: { fontWeight: 600 },
      subtitle2: { fontWeight: 600 },
      button: {
        fontWeight: 600,
        textTransform: "none",
      },
    },
    shape: {
      borderRadius: 16,
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          "*, *::before, *::after": {
            boxSizing: "border-box",
          },
          body: {
            backgroundColor: t.background,
            color: t.onSurface,
            transition: "background-color 200ms ease, color 200ms ease",
          },
          "*:focus-visible": {
            outline: `2px solid ${t.primary}`,
            outlineOffset: "2px",
          },
          "@media (prefers-reduced-motion: reduce)": {
            "*": {
              animationDuration: "0.01ms !important",
              animationIterationCount: "1 !important",
              transitionDuration: "0.01ms !important",
            },
          },
        },
      },
      MuiPaper: {
        defaultProps: {
          elevation: 0,
        },
        styleOverrides: {
          root: {
            backgroundImage: "none",
            boxShadow: "none",
            backgroundColor: t.surface,
            border: `1px solid ${mode === "dark" ? "rgba(146, 131, 116, 0.25)" : "rgba(124, 111, 100, 0.28)"}`,
            transition: "background-color 200ms ease, border-color 200ms ease",
          },
        },
      },
      MuiCard: {
        defaultProps: {
          elevation: 0,
        },
        styleOverrides: {
          root: {
            borderRadius: 16,
            boxShadow: "none",
            backgroundColor: t.surface,
          },
        },
      },
      MuiDialog: {
        styleOverrides: {
          paper: {
            borderRadius: 28,
            backgroundColor: t.surfaceContainer,
          },
        },
      },
      MuiButton: {
        styleOverrides: {
          root: {
            borderRadius: 9999,
            paddingLeft: 18,
            paddingRight: 18,
            transition: "background-color 200ms ease, transform 200ms ease",
          },
        },
      },
      MuiChip: {
        styleOverrides: {
          root: {
            borderRadius: 9999,
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: "0.75rem",
            fontWeight: 500,
          },
        },
      },
      MuiTextField: {
        defaultProps: {
          size: "small",
        },
      },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12,
            backgroundColor: t.surfaceContainer,
            "& fieldset": {
              borderColor: mode === "dark" ? "rgba(146,131,116,0.35)" : "rgba(124,111,100,0.4)",
            },
            "&:hover fieldset": {
              borderColor: t.outline,
            },
            "&.Mui-focused fieldset": {
              borderColor: t.primary,
            },
          },
        },
      },
      MuiTableCell: {
        styleOverrides: {
          head: {
            backgroundColor: t.surfaceContainer,
            color: t.onSurface,
            fontWeight: 700,
          },
          root: {
            borderBottom: `1px solid ${mode === "dark" ? "rgba(146,131,116,0.22)" : "rgba(124,111,100,0.24)"}`,
          },
        },
      },
    },
  });
}
