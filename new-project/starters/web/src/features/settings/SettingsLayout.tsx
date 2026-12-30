import { NavLink, Outlet } from "react-router";

// One page per subject. The name is one or two words.
const PAGES = [{ to: "/settings/appearance", name: "Appearance" }];

export function SettingsLayout() {
  return (
    <>
      <h1>Settings</h1>
      <nav aria-label="Settings">
        {PAGES.map(({ to, name }) => (
          <NavLink key={to} to={to}>
            {name}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </>
  );
}
