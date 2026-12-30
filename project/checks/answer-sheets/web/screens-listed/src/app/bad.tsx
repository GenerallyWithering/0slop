import { Route, Routes } from "react-router";

export const Bad = () => (
  <Routes>
    <Route path="/people" element={<People />} /> {/* BAD */}
    <Route path="/settings" element={<Settings />}>
      <Route path="sounds" element={<Sounds />} /> {/* BAD */}
    </Route>
    <Route element={<Bill />} path="/bills/:id/edit" /> {/* BAD */}
  </Routes>
);
