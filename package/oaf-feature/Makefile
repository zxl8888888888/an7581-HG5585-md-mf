include $(TOPDIR)/rules.mk

PKG_NAME:=oaf-feature
PKG_VERSION:=26.12.08
PKG_RELEASE:=1
PKGARCH:=all

include $(INCLUDE_DIR)/package.mk

define Build/Compile
endef

define Package/oaf-feature
  SECTION:=net
  CATEGORY:=Network
  TITLE:=OAF feature library (887 apps, v4.0)
  DEPENDS:=+appfilter
  PKGARCH:=all
endef

define Package/oaf-feature/description
  Separate OAF feature library for feature.bin import builds.
  The appfilter package itself does not contain feature.bin.
endef

define Package/oaf-feature/install
	$(INSTALL_DIR) $(1)/etc/fwxd
	$(INSTALL_DATA) ./files/feature.bin $(1)/etc/fwxd/feature.bin
endef

$(eval $(call BuildPackage,oaf-feature))
