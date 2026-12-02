import { useEffect, useRef } from "react";

export function useAutoScroll(dependencies) {
  const ref = useRef(null);

  useEffect(() => {
    const element = ref.current;

    if (!element) {
      return;
    }

    element.scrollTo({
      top: element.scrollHeight,
      behavior: "smooth"
    });
  // The hook receives the dynamic values that should trigger scrolling.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, dependencies);

  return ref;
}
