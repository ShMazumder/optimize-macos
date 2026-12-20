cask "mac-opt" do
  version "0.2.0"
  sha256 "fd82fc23fc21d0e236acc169c0b2897bb1517ddc1e423b9974048643729ca107"

  url "https://github.com/ShMazumder/optimize-macos/releases/download/v#{version}/MacOpt-#{version}-universal.dmg"
  name "mac-opt"
  desc "Native macOS developer storage optimizer and disk cleaner"
  homepage "https://github.com/ShMazumder/optimize-macos"

  depends_on macos: ">= :sonoma"

  app "MacOpt.app"

  caveats <<~EOS
    MacOpt.app is currently ad-hoc signed. On first launch, if macOS Gatekeeper
    blocks it, run:
      xattr -cr /Applications/MacOpt.app
  EOS
end
