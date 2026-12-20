cask "mac-opt" do
  version "0.2.0"
  sha256 "REPLACE_AFTER_UNIVERSAL_DMG_BUILD"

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
