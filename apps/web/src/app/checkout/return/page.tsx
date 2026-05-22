import { Suspense } from "react";
import { CheckoutReturnPage } from "@/components/journey/CheckoutReturnPage";
import { Loading } from "@/components/ui";

export default function Page() {
  return (
    <Suspense fallback={<Loading label="Loading checkout return" />}>
      <CheckoutReturnPage />
    </Suspense>
  );
}
