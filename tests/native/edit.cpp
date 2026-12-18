// SPDX-License-Identifier: GPL-2.0-or-later
// Mimic edits through the original KXStitch document API, independent of the CLI.
#include "Document.h"
#include "DocumentFloss.h"
#include <KLocalizedString>
#include <QApplication>
#include <QFile>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    app.setApplicationName("kxstitch");
    KLocalizedString::setApplicationDomain("kxstitch");
    const auto args = app.arguments();
    if (args.size() < 5)
        return 2;
    QFile input(args[1]), output(args[2]);
    if (!input.open(QIODevice::ReadOnly))
        return 3;
    QDataStream in(&input);
    Document doc;
    doc.readKXStitch(in);
    if (args[3] == "metric" && args.size() == 6) {
        doc.setProperty("clothCountUnits", int(Configuration::EnumEditor_ClothCountUnits::Centimeters));
        doc.setProperty("horizontalClothCount", args[4].toDouble());
        doc.setProperty("verticalClothCount", args[5].toDouble());
    } else if (args[3] == "rename" && args.size() == 6) {
        for (auto f : doc.pattern()->palette().flosses()) {
            if (f->flossName() == args[4])
                f->setFlossName(args[5]);
        }
    } else if (args[3] == "metadata") {
        doc.setProperty("csw.strands.v1", args[4]);
    } else if (args[3] == "notes") {
        doc.setProperty("instructions", args[4]);
    } else if (args[3] == "strands" && args.size() == 7) {
        auto &pal = doc.pattern()->palette();
        for (auto *f : pal.flosses()) {
            if (f->flossName() == args[4]) {
                f->setStitchStrands(args[5].toInt());
                f->setBackstitchStrands(args[6].toInt());
            }
        }
    } else if (args[3] == "replace" && args.size() == 7) {
        auto &pal = doc.pattern()->palette();
        auto &grid = doc.pattern()->stitches();
        const auto flosses = pal.flosses();
        int from = -1, to = -1;
        for (auto it = flosses.cbegin(); it != flosses.cend(); ++it) {
            if (it.value()->flossName() == args[4])
                from = it.key();
            if (it.value()->flossName() == args[5])
                to = it.key();
        }
        if (from == -1 || to == -1)
            return 7;
        auto replace = [=](auto *s) {
            if (s->colorIndex == from)
                s->colorIndex = to;
        };
        for (int y = 0; y < grid.height(); ++y)
            for (int x = 0; x < grid.width(); ++x)
                if (auto *q = grid.stitchQueueAt(x, y))
                    for (auto *s : *q)
                        replace(s);
        for (auto *b : grid.backstitches())
            replace(b);
        for (auto *k : grid.knots())
            replace(k);
        if (args[6] == "clear")
            delete pal.remove(from);
    } else {
        return 4;
    }
    if (!output.open(QIODevice::WriteOnly))
        return 5;
    QDataStream out(&output);
    doc.write(out);
    return out.status() == QDataStream::Ok ? 0 : 6;
}
