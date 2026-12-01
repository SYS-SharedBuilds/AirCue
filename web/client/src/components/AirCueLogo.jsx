import React, { useState } from 'react';

const DEFAULT_LOGO_URL =
  'https://lh3.googleusercontent.com/aida-public/AB6AXuBqgKCzw3bD0Dru7TZiRGhu6gRDZJw2OizfI9X6s6KcLhetsYoDFjyMRpz3IFbTHpaUl5PEoEFwPT_KrOf0ziTgxJOl_84ejjMqAN1pfxIdGIJx_MfFSZKRkoS0cTsxEojqtBjElM_DW-xVw30Q5MHFStN65epSN1O98jKXyImplodHObUN6lAJbN-KVupv4pj2cgcSnWoC1BtJdp9l2fEJAD2KOWC1X_iarq1QUGI';

export default function AirCueLogo({ className = 'h-8 w-8 object-contain' }) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div
        className={`flex items-center justify-center rounded-lg bg-primary text-on-primary ${className}`}
        aria-label="AirCue Logo"
      >
        <span className="material-symbols-outlined text-[20px]">air</span>
      </div>
    );
  }

  return (
    <img
      src={DEFAULT_LOGO_URL}
      alt="AirCue Logo"
      className={className}
      onError={() => setFailed(true)}
    />
  );
}
