import { useCallback, useMemo, useState } from "react";
import { Alert, CssBaseline, Snackbar, ThemeProvider } from "@mui/material";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "./api/client";
import type { CandidateResponse, ResumeData } from "./api/types";
import { AppShell, NavTab } from "./components/AppShell";
import { CandidatesPage } from "./pages/CandidatesPage";
import { MatchPage } from "./pages/MatchPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { UploadPage } from "./pages/UploadPage";
import { buildGruvboxTheme, GruvboxMode } from "./theme/gruvboxTheme";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      refetchOnWindowFocus: false,
    },
  },
});

interface ToastState {
  open: boolean;
  message: string;
  severity: "info" | "success" | "warning" | "error";
}

function ResumeParserApp({
  themeMode,
  onToggleTheme,
}: {
  themeMode: GruvboxMode;
  onToggleTheme: () => void;
}) {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState<NavTab>("upload");
  const [globalSearch, setGlobalSearch] = useState("");
  const [activeCandidateId, setActiveCandidateId] = useState<string | null>(null);
  const [matchCandidateIds, setMatchCandidateIds] = useState<string[]>([]);
  const [toast, setToast] = useState<ToastState>({
    open: false,
    message: "",
    severity: "info",
  });

  const notify = useCallback(
    (message: string, severity: "info" | "success" | "warning" | "error" = "info") => {
      setToast({ open: true, message, severity });
    },
    [],
  );

  const { data: health, refetch: refetchHealth } = useQuery({
    queryKey: ["health"],
    queryFn: apiClient.getHealth,
    refetchInterval: 15_000,
    retry: false,
  });

  const { data: activeCandidate, isLoading: candidateLoading } = useQuery({
    queryKey: ["candidate", activeCandidateId],
    queryFn: () => apiClient.getCandidate(activeCandidateId!),
    enabled: Boolean(activeCandidateId),
  });

  const handleOpenCandidate = useCallback(
    (id: string, initialData?: CandidateResponse | null) => {
      if (initialData) {
        qc.setQueryData(["candidate", id], initialData);
      }
      setActiveCandidateId(id);
      setActiveTab("review");
      void qc.invalidateQueries({ queryKey: ["candidates"] });
    },
    [qc],
  );

  const handleSaveCandidate = async (id: string, parsed: ResumeData) => {
    try {
      const updated = await apiClient.updateCandidate(id, parsed, true);
      qc.setQueryData(["candidate", id], updated);
      await qc.invalidateQueries({ queryKey: ["candidates"] });
      notify("Candidate verified and saved.", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save changes.", "error");
    }
  };

  const handleDeleteCandidate = async (id: string) => {
    try {
      await apiClient.deleteCandidate(id);
      if (activeCandidateId === id) {
        setActiveCandidateId(null);
      }
      await qc.invalidateQueries({ queryKey: ["candidates"] });
      await qc.invalidateQueries({ queryKey: ["candidates-for-match"] });
      notify("Candidate deleted.", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete candidate.", "error");
    }
  };

  const handleDeleteAllData = async () => {
    try {
      await apiClient.deleteAllData();
      setActiveCandidateId(null);
      setMatchCandidateIds([]);
      await qc.invalidateQueries();
      notify("All local candidate data deleted.", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to clear data.", "error");
    }
  };

  return (
    <>
      <AppShell
        activeTab={activeTab}
        onNavigate={setActiveTab}
        hasActiveCandidate={Boolean(activeCandidateId)}
        globalSearch={globalSearch}
        onGlobalSearchChange={setGlobalSearch}
        onGlobalSearchSubmit={() => setActiveTab("candidates")}
        themeMode={themeMode}
        onToggleTheme={onToggleTheme}
        health={health}
      >
        {activeTab === "upload" && (
          <UploadPage onOpenCandidate={handleOpenCandidate} onNotify={notify} />
        )}
        {activeTab === "review" && (
          <ReviewPage
            candidate={activeCandidate ?? null}
            loading={candidateLoading}
            onSave={handleSaveCandidate}
            onSendToMatch={(id) => {
              setMatchCandidateIds([id]);
              setActiveTab("match");
            }}
            onBackToUpload={() => setActiveTab("upload")}
          />
        )}
        {activeTab === "candidates" && (
          <CandidatesPage
            globalSearch={globalSearch}
            onOpenCandidate={(id) => handleOpenCandidate(id)}
            onMatchSelected={(ids) => {
              setMatchCandidateIds(ids);
              setActiveTab("match");
            }}
            onDeleteCandidate={handleDeleteCandidate}
            onGoUpload={() => setActiveTab("upload")}
          />
        )}
        {activeTab === "match" && (
          <MatchPage
            initialSelectedIds={matchCandidateIds}
            onOpenCandidate={(id) => handleOpenCandidate(id)}
            onNotify={notify}
          />
        )}
        {activeTab === "settings" && (
          <SettingsPage
            themeMode={themeMode}
            onToggleTheme={onToggleTheme}
            health={health}
            onRefreshHealth={async () => {
              const res = await refetchHealth();
              return res.data;
            }}
            onDeleteAllData={handleDeleteAllData}
            onNotify={notify}
          />
        )}
      </AppShell>

      <Snackbar
        open={toast.open}
        autoHideDuration={4500}
        onClose={() => setToast((prev) => ({ ...prev, open: false }))}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
      >
        <Alert
          severity={toast.severity}
          variant="filled"
          onClose={() => setToast((prev) => ({ ...prev, open: false }))}
          sx={{ borderRadius: 4 }}
        >
          {toast.message}
        </Alert>
      </Snackbar>
    </>
  );
}

export function App() {
  const [themeMode, setThemeMode] = useState<GruvboxMode>(() => {
    const saved = localStorage.getItem("resume-parser-theme");
    return saved === "light" ? "light" : "dark";
  });

  const theme = useMemo(() => buildGruvboxTheme(themeMode), [themeMode]);

  const toggleTheme = () => {
    setThemeMode((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      localStorage.setItem("resume-parser-theme", next);
      return next;
    });
  };

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider theme={theme}>
        <CssBaseline />
        <ResumeParserApp themeMode={themeMode} onToggleTheme={toggleTheme} />
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
