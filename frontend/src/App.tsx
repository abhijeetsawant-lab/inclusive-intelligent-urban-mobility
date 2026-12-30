import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { LanguageProvider } from "./hooks/useLanguage";
import { AboutPage } from "./pages/AboutPage";
import { AccessibilityPage } from "./pages/AccessibilityPage";
import { AssistantPage } from "./pages/AssistantPage";
import { DataSourcesPage } from "./pages/DataSourcesPage";
import { HomeDashboardPage } from "./pages/HomeDashboardPage";
import { JourneyPlannerPage } from "./pages/JourneyPlannerPage";
import { MapPage } from "./pages/MapPage";

export function App() {
  return (
    <LanguageProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<HomeDashboardPage />} />
            <Route path="/planner" element={<JourneyPlannerPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/map" element={<MapPage />} />
            <Route path="/accessibility" element={<AccessibilityPage />} />
            <Route path="/data-sources" element={<DataSourcesPage />} />
            <Route path="/about" element={<AboutPage />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </LanguageProvider>
  );
}

export default App;
