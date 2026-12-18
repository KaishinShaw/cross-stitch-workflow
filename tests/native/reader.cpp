// SPDX-License-Identifier: GPL-2.0-or-later
#include "Document.h"
#include "DocumentFloss.h"
#include <KLocalizedString>
#include <QtTest>

class StockReader : public QObject {
    Q_OBJECT
  private slots:
    void checkSample() {
        QCoreApplication::setApplicationName("kxstitch");
        KLocalizedString::setApplicationDomain("kxstitch");
        QFile file("sample.kxs");
        QVERIFY2(file.open(QIODevice::ReadOnly), "No KXS created");
        QDataStream in(&file);
        Document doc;
        doc.readKXStitch(in);
        auto &grid = doc.pattern()->stitches();
        QCOMPARE(grid.width(), 3);
        QCOMPARE(grid.height(), 2);
        QVERIFY(!grid.stitchQueueAt(0, 0));
        auto &pal = doc.pattern()->palette();
        const QStringList names = {"310", "B5200", "01"};
        QSet<int> symbols;
        for (int i = 0; i < 3; ++i) {
            auto *q = grid.stitchQueueAt(i, 1);
            QVERIFY(q && q->size() == 1);
            QCOMPARE(q->first()->type, Stitch::Full);
            auto *f = pal.floss(q->first()->colorIndex);
            QVERIFY(f);
            QCOMPARE(f->flossName(), names[i]);
            QVERIFY(f->stitchSymbol() > 0);
            symbols.insert(f->stitchSymbol());
        }
        QCOMPARE(symbols.size(), 3);
        QCOMPARE(doc.property("horizontalClothCount").toDouble(), 14.);
        QCOMPARE(doc.property("clothCountUnits").toInt(),
                 int(Configuration::EnumEditor_ClothCountUnits::Inches));
    }
};
QTEST_MAIN(StockReader)
#include "reader.moc"
