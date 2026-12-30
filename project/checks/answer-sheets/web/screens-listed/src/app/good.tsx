import { Route, Routes } from "react-router";

export const Good = () => (
  <Routes>
    <Route path="/" element={<Home />} />
    <Route path="/bills/:id" element={<Bill />} />
    <Route path="/settings" element={<Settings />}>
      <Route path="look" element={<Look />} />
    </Route>
    <Route path="*" element={<NotFound />} />
  </Routes>
);
