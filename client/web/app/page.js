import { redirect } from "next/navigation";

// The site address has no page of its own: send people to the app.
// /analyze sends logged-out visitors on to the login page.
export default function Home() {
  redirect("/analyze");
}
