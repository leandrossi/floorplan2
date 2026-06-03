import { Suspense } from "react";
import { AdminLoginPage } from "@/components/admin/AdminPages";

export default function Page() {
  return (
    <Suspense fallback={null}>
      <AdminLoginPage />
    </Suspense>
  );
}
