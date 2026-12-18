// SPDX-License-Identifier: GPL-2.0-or-later
#include <KLocalizedString>
#include <QApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSaveFile>
#include <QFile>
#include <iostream>
#include "Document.h"
#include "FlossScheme.h"
#include "SchemeManager.h"
#include "SymbolManager.h"
#include "SymbolLibrary.h"

using namespace std;

static void require(bool ok, QString message) {
    if (!ok) throw runtime_error(message.toStdString());
}

static void create(Document &doc, QJsonObject obj) {
    int w = obj["width"].toInt(), h = obj["height"].toInt();
    require(w>0 && h>0 && qint64(w)*h<=4000000, "Invalid grid");
    auto &grid = doc.pattern()->stitches();
    grid.resize(w,h);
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
    QMap<QString,int> index;
    for (auto item : obj["palette"].toArray()) {
        auto name = item.toString();
        auto f = scheme->find(name);
        require(f && !index.contains(name), "Invalid color "+name);
        int id = index.size();
        index.insert(name,id);
        auto symbol = pal.freeSymbol();
        require(symbol>0, "Symbol capacity exceeded");
        auto entry = new DocumentFloss(name,symbol,Qt::SolidLine,2,1);
        entry->setFlossColor(f->color());
        pal.add(id,entry);
    }
    for (auto item : obj["stitches"].toArray()) {
        auto a = item.toArray();
        QPoint p(a.at(0).toInt(-1),a.at(1).toInt(-1));
        auto name = a.at(3).toString();
        require(p.x()>=0 && p.x()<w && p.y()>=0 && p.y()<h && index.contains(name), "Invalid stitch");
        grid.addStitch(p,Stitch::Full,index[name]);
    }
}

static QJsonObject inspect(Document &doc) {
    auto &grid = doc.pattern()->stitches();
    auto &pal = doc.pattern()->palette();
    QJsonArray colors, stitches;
    for (auto f : pal.flosses()) {
        colors.append(QJsonObject{{"code",f->flossName()},{"hex",f->flossColor().name()},
                                 {"symbol",f->stitchSymbol()},{"strands",f->stitchStrands()},
                                 {"back",f->backstitchStrands()}});
    }
    auto code = [&](int id) {
        auto f = pal.floss(id);
        require(f, "Stitch with missing palette entry");
        return f->flossName();
    };
    for (int y=0; y<grid.height(); ++y)
        for (int x=0; x<grid.width(); ++x)
            if (auto queue = grid.stitchQueueAt(x,y))
                for (auto s : *queue)
                    stitches.append(QJsonArray{x,y,int(s->type),code(s->colorIndex)});
    double ct = doc.property("horizontalClothCount").toDouble();
    if (doc.property("clothCountUnits").toInt()==Configuration::EnumEditor_ClothCountUnits::Centimeters)
        ct *= 2.54;
    return {{"width",grid.width()},{"height",grid.height()},{"ct",ct},
            {"title",doc.property("title").toString()},{"palette",colors},{"stitches",stitches}};
}

int main(int argc, char **argv) {
    QApplication app(argc,argv);
    app.setApplicationName("kxstitch");
    KLocalizedString::setApplicationDomain("kxstitch");
    try {
        require(argc==3, "Expected command and path");
        QString verb = argv[1];
        require(SymbolManager::libraries().contains("kxstitch"),"Missing symbols");
        Document doc;
        if (verb=="create") {
            QFile input;
            require(input.open(stdin, QIODevice::ReadOnly),"Cannot read input");
            create(doc,QJsonDocument::fromJson(input.readAll()).object());
            QSaveFile out(argv[2]);
            require(out.open(QIODevice::WriteOnly),out.errorString());
            QDataStream stream(&out);
            doc.write(stream);
            require(out.commit(),out.errorString());
        } else {
            QFile in(argv[2]);
            require(verb=="inspect" && in.open(QIODevice::ReadOnly), "Cannot open KXS");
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
