import { Link } from "react-router-dom";
import { PageFade } from "@/components/layout/PageFade";
import { buttonClasses } from "@/components/ui/Button";

export default function NotFoundPage() {
  return (
    <PageFade className="mx-auto max-w-[1400px] px-4 py-24 sm:px-6 lg:px-10">
      <h1 className="text-4xl font-semibold tracking-tighter">Page not found</h1>
      <p className="mt-3 max-w-[50ch] text-muted">This address does not match anything in the app.</p>
      <Link to="/" className={buttonClasses("primary", "md", "mt-8")}>
        Go to the home page
      </Link>
    </PageFade>
  );
}
