// SPDX-License-Identifier: GPL-2.0-or-later
#include "Document.h"
#include "FlossScheme.h"
#include "SchemeManager.h"
#include "Symbol.h"
#include "SymbolLibrary.h"
#include "SymbolManager.h"
#include <KLocalizedString>
#include <QApplication>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSaveFile>
#include <iostream>

using namespace std;

static void require(bool ok, QString message) {
    if (!ok)
        throw runtime_error(message.toStdString());
}

static void create(Document &doc, QJsonObject obj) {
    int w = obj["width"].toInt(), h = obj["height"].toInt();
    require(w > 0 && h > 0 && qint64(w) * h <= 4000000, "Invalid grid");
    auto &grid = doc.pattern()->stitches();
    grid.resize(w, h);
    const auto ct = obj["ct"].toDouble();
    doc.setProperty("horizontalClothCount", ct);
    doc.setProperty("verticalClothCount", ct);
    doc.setProperty("clothCountUnits", int(Configuration::EnumEditor_ClothCountUnits::Inches));
    doc.setProperty("title", obj["title"].toString());
    auto &pal = doc.pattern()->palette();
    pal.setSchemeName("DMC");
    pal.setSymbolLibrary("kxstitch");
    auto scheme = SchemeManager::scheme("DMC");
    require(scheme, "Missing DMC");
    auto rules = obj["strands"].toObject();
    doc.setProperty("csw.strands.v1", QString::fromUtf8(QJsonDocument(rules).toJson(QJsonDocument::Compact)));
    doc.setProperty("instructions", obj["instructions"].toString());
    QMap<QString, int> index;
    for (auto item : obj["palette"].toArray()) {
        auto name = item.toString();
        auto f = scheme->find(name);
        require(f && !index.contains(name), "Invalid color " + name);
        int id = index.size();
        index.insert(name, id);
        auto symbol = pal.freeSymbol();
        require(symbol > 0, "Symbol capacity exceeded");
        auto spec = rules[name].toObject();
        auto entry =
            new DocumentFloss(name, symbol, Qt::SolidLine, spec["normal"].toInt(2), spec["back"].toInt(1));
        entry->setFlossColor(f->color());
        pal.add(id, entry);
    }
    for (auto item : obj["stitches"].toArray()) {
        auto a = item.toArray();
        QPoint p(a.at(0).toInt(-1), a.at(1).toInt(-1));
        auto name = a.at(3).toString();
        require(p.x() >= 0 && p.x() < w && p.y() >= 0 && p.y() < h && index.contains(name), "Invalid stitch");
        int mask = a.at(2).toInt();
        require(mask > 0 && mask <= 15, "Unsupported mask");
        grid.addStitch(p, static_cast<Stitch::Type>(mask), index[name]);
    }
    auto point = [&](const QJsonArray &a, int i) {
        int x = a.at(i).toInt(-1), y = a.at(i + 1).toInt(-1);
        require(x >= 0 && x <= 2 * w && y >= 0 && y <= 2 * h && index.contains(a.last().toString()),
                "Invalid point");
        return QPoint(x, y);
    };
    for (auto row : obj["lines"].toArray()) {
        auto a = row.toArray();
        grid.addBackstitch(point(a, 0), point(a, 2), index.value(a.last().toString()));
    }
    for (auto row : obj["knots"].toArray()) {
        auto a = row.toArray();
        grid.addFrenchKnot(point(a, 0), index.value(a.last().toString()));
    }
}

static QJsonObject inspect(Document &doc) {
    auto &grid = doc.pattern()->stitches();
    auto &pal = doc.pattern()->palette();
    QJsonArray colors, stitches;
    auto *lib = SymbolManager::library(pal.symbolLibrary());
    require(lib && pal.schemeName() == "DMC" && pal.symbolLibrary() == "kxstitch",
            "Expected DMC and kxstitch symbols");
    for (auto f : pal.flosses()) {
        auto sym = lib->symbol(f->stitchSymbol());
        QByteArray bytes;
        QDataStream pathStream(&bytes, QIODevice::WriteOnly);
        pathStream.setVersion(QDataStream::Qt_6_0);
        pathStream << sym.path();
        colors.append(QJsonObject{{"code", f->flossName()},
                                  {"hex", f->flossColor().name()},
                                  {"path", QString::fromLatin1(bytes.toBase64())},
                                  {"fill", sym.filled()},
                                  {"line_width", sym.lineWidth()},
                                  {"symbol", f->stitchSymbol()},
                                  {"strands", f->stitchStrands()},
                                  {"back", f->backstitchStrands()}});
    }
    auto code = [&](int id) {
        auto f = pal.floss(id);
        require(f, "Stitch with missing palette entry");
        return f->flossName();
    };
    for (int y = 0; y < grid.height(); ++y)
        for (int x = 0; x < grid.width(); ++x)
            if (auto queue = grid.stitchQueueAt(x, y))
                for (auto s : *queue)
                    stitches.append(QJsonArray{x, y, int(s->type), code(s->colorIndex)});
    QJsonArray lines, knots;
    for (auto b : grid.backstitches())
        lines.append(QJsonArray{b->start.x(), b->start.y(), b->end.x(), b->end.y(), code(b->colorIndex)});
    for (auto k : grid.knots())
        knots.append(QJsonArray{k->position.x(), k->position.y(), code(k->colorIndex)});
    const auto raw = doc.property("csw.strands.v1");
    auto rules = QJsonDocument::fromJson(raw.toString().toUtf8());
    require(!raw.isValid() || rules.isObject(), "Invalid strand rules: expected a JSON object");
    auto notes = doc.property("instructions").toString();
    require(raw.isValid() || !notes.split('\n').contains("CSW/1"), "Missing strand rules");
    double ct = doc.property("horizontalClothCount").toDouble();
    require(ct == doc.property("verticalClothCount").toDouble(), "Unsupported unequal cloth counts");
    QJsonObject data{{"width", grid.width()},
                     {"height", grid.height()},
                     {"ct", ct},
                     {"instructions", notes},
                     // Send the source text so Python can still detect duplicate members.
                     {"strands", raw.isValid() ? raw.toString() : QStringLiteral("{}")},
                     {"lines", lines},
                     {"knots", knots},
                     {"title", doc.property("title").toString()},
                     {"palette", colors},
                     {"stitches", stitches}};
    if (doc.property("clothCountUnits").toInt() == Configuration::EnumEditor_ClothCountUnits::Centimeters) {
        data.insert("source_per_cm", ct);
        data.insert("ct", ct * 2.54);
    }
    return data;
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    app.setApplicationName("kxstitch");
    KLocalizedString::setApplicationDomain("kxstitch");
    try {
        require(argc == 3, "Expected command and path");
        QString verb = argv[1];
        require(SymbolManager::libraries().contains("kxstitch"), "Missing symbols");
        Document doc;
        if (verb == "create") {
            QFile input;
            require(input.open(stdin, QIODevice::ReadOnly), "Cannot read input");
            create(doc, QJsonDocument::fromJson(input.readAll()).object());
            QSaveFile out(argv[2]);
            require(out.open(QIODevice::WriteOnly), out.errorString());
            QDataStream stream(&out);
            doc.write(stream);
            require(out.commit(), out.errorString());
        } else {
            QFile in(argv[2]);
            require(verb == "inspect" && in.open(QIODevice::ReadOnly), "Cannot open KXS");
            QDataStream stream(&in);
            doc.readKXStitch(stream);
            cout << QJsonDocument(inspect(doc)).toJson(QJsonDocument::Compact).constData();
        }
    } catch (const exception &e) {
        cerr << e.what() << endl;
        return 1;
    } catch (...) {
        cerr << "KXStitch rejected document" << endl;
        return 1;
    }
}
