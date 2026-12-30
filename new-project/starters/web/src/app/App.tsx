import { Link, Navigate, Route, Routes } from "react-router";
import { AppearancePage } from "../features/settings/AppearancePage";
import { SettingsLayout } from "../features/settings/SettingsLayout";
import { Home } from "./Home";

export function App() {
  return (
    <>
      <header>
        <Link to="/">APP_NAME</Link>
        <Link to="/settings">Settings</Link>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/settings" element={<SettingsLayout />}>
            <Route index element={<Navigate to="appearance" replace />} />
            <Route path="appearance" element={<AppearancePage />} />
          </Route>
        </Routes>
      </main>
    </>
  );
}
