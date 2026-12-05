# Copyright 2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit cmake

DESCRIPTION="Software MIDI synthesizer library with OPL3 emulation"
HOMEPAGE="https://github.com/Wohlstand/libADLMIDI"
SRC_URI="https://github.com/Wohlstand/libADLMIDI/archive/refs/tags/v${PV}.tar.gz
	-> ${P}.tar.gz"
S="${WORKDIR}/libADLMIDI-${PV}"

LICENSE="GPL-3+ LGPL-2.1+ LGPL-3+ MIT"
SLOT="0"
KEYWORDS="~amd64"

src_configure() {
	local mycmakeargs=(
		-DlibADLMIDI_STATIC=OFF
		-DlibADLMIDI_SHARED=ON
		-DWITH_MIDI_SEQUENCER=ON
		-DWITH_EMBEDDED_BANKS=ON
		-DWITH_HQ_RESAMPLER=OFF
		-DUSE_NUKED_EMULATOR=ON
		-DUSE_DOSBOX_EMULATOR=OFF
		-DUSE_OPAL_EMULATOR=OFF
		-DUSE_JAVA_EMULATOR=OFF
		-DUSE_ESFMU_EMULATOR=OFF
		-DUSE_MAME_EMULATOR=OFF
		-DUSE_YMFM_EMULATOR=OFF
		-DWITH_UNIT_TESTS=OFF
	)
	cmake_src_configure
}
